#include <Wire.h>
#include <WiFi.h>
#include <math.h>

// ---------------- Configurações Wi-Fi (AP) ----------------
const char*    AP_SSID         = "Andador-ESP32";
const char*    AP_PASS         = "12345678";
const uint16_t TCP_PORT        = 5000;

WiFiServer server(TCP_PORT);
WiFiClient client;

// ---------------- Configurações IMU ----------------
const uint8_t  MPU_ADDR        = 0x68;
const uint8_t  PIN_SDA         = 21;
const uint8_t  PIN_SCL         = 22;

const float    ACC_SENS        = 16384.0f;   // LSB/g (±2g)
const float    GYR_SENS        = 131.0f;     // LSB/(°/s) (±250°/s)
const float    DEG2RAD         = 0.01745329252f;

const uint32_t SAMPLE_PERIOD_MS = 20;        // 50 Hz
const float    ALPHA           = 0.2f;       // y[k] = ALPHA*|a| + (1-ALPHA)*y[k-1]
const float    STEP_THRESHOLD  = 1.15f;      // g (ajustar em testes no andador)
const uint32_t STEP_MIN_GAP_MS = 300;        // intervalo mínimo entre passos (ms)
const uint32_t CADENCE_WINDOW_MS = 10000;    // janela de 10 s para Q0/dt
const bool     PRINT_RAW_CSV   = true;

// ---------------- Variáveis de estado ----------------
struct Z6 {
  float ax, ay, az; // g
  float wx, wy, wz; // rad/s
};

float    yFilt            = 1.0f;
bool     aboveThresh      = false;
uint32_t lastStepMs       = 0;
uint32_t stepCount        = 0;
uint32_t Q0               = 0;
uint32_t windowStartMs    = 0;
float    cadenceSpm       = 0.0f;
float    lastStepInterval = 0.0f;
float    cadenceInst      = 0.0f;
float    gyroBias[3]      = {0, 0, 0};

// Envia linha tanto para Serial quanto para o cliente TCP conectado
void emitLine(const String &line) {
  Serial.println(line);
  if (client && client.connected()) {
    client.println(line);
  }
}

bool readRaw(int16_t raw[6]) {
  Wire.beginTransmission(MPU_ADDR);
  Wire.write(0x3B);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom((int)MPU_ADDR, 14) != 14) return false;

  raw[0] = (Wire.read() << 8) | Wire.read();
  raw[1] = (Wire.read() << 8) | Wire.read();
  raw[2] = (Wire.read() << 8) | Wire.read();
  Wire.read(); Wire.read();
  raw[3] = (Wire.read() << 8) | Wire.read();
  raw[4] = (Wire.read() << 8) | Wire.read();
  raw[5] = (Wire.read() << 8) | Wire.read();
  return true;
}

void writeReg(uint8_t reg, uint8_t val) {
  Wire.beginTransmission(MPU_ADDR);
  Wire.write(reg);
  Wire.write(val);
  Wire.endTransmission();
}

void calibrateGyro(uint16_t n = 200) {
  emitLine("# Calibrando giroscopio (mantenha o andador parado)...");
  double sum[3] = {0, 0, 0};
  uint16_t ok = 0;
  int16_t raw[6];

  for (uint16_t i = 0; i < n; i++) {
    if (readRaw(raw)) {
      sum[0] += raw[3];
      sum[1] += raw[4];
      sum[2] += raw[5];
      ok++;
    }
    delay(5);
  }
  if (ok > 0) {
    for (int i = 0; i < 3; i++) gyroBias[i] = sum[i] / ok;
  }
  emitLine("# Calibracao concluida.");
}

Z6 convert(const int16_t raw[6]) {
  Z6 z;
  z.ax = raw[0] / ACC_SENS;
  z.ay = raw[1] / ACC_SENS;
  z.az = raw[2] / ACC_SENS;
  z.wx = ((raw[3] - gyroBias[0]) / GYR_SENS) * DEG2RAD;
  z.wy = ((raw[4] - gyroBias[1]) / GYR_SENS) * DEG2RAD;
  z.wz = ((raw[5] - gyroBias[2]) / GYR_SENS) * DEG2RAD;
  return z;
}

bool detectStep(const Z6 &z, uint32_t nowMs, float &accMag) {
  accMag = sqrtf(z.ax * z.ax + z.ay * z.ay + z.az * z.az);
  yFilt  = ALPHA * accMag + (1.0f - ALPHA) * yFilt;

  bool stepped = false;
  if (!aboveThresh && yFilt > STEP_THRESHOLD) {
    if (nowMs - lastStepMs >= STEP_MIN_GAP_MS) {
      stepped = true;
      stepCount++;
      Q0++;
      if (lastStepMs > 0) {
        lastStepInterval = (nowMs - lastStepMs) / 1000.0f;
        cadenceInst = 60.0f / lastStepInterval;
      }
      lastStepMs = nowMs;
    }
    aboveThresh = true;
  } else if (aboveThresh && yFilt < STEP_THRESHOLD) {
    aboveThresh = false;
  }
  return stepped;
}

void updateCadence(uint32_t nowMs) {
  uint32_t dtMs = nowMs - windowStartMs;
  if (dtMs >= CADENCE_WINDOW_MS) {
    float dtMin = dtMs / 60000.0f;
    cadenceSpm = Q0 / dtMin;
    char buf[160];
    snprintf(buf, sizeof(buf),
             "# CADENCIA: %.1f passos/min (Q0=%lu em %.1f s) | total=%lu",
             cadenceSpm, (unsigned long)Q0, dtMs / 1000.0f,
             (unsigned long)stepCount);
    emitLine(String(buf));
    Q0 = 0;
    windowStartMs = nowMs;
  }
}

void setup() {
  Serial.begin(115200);
  delay(500);

  Wire.begin(PIN_SDA, PIN_SCL);
  Wire.setClock(400000);

  writeReg(0x6B, 0x00);
  writeReg(0x1C, 0x00);
  writeReg(0x1B, 0x00);
  writeReg(0x1A, 0x03);

  calibrateGyro();

  WiFi.mode(WIFI_AP);
  WiFi.softAP(AP_SSID, AP_PASS);
  server.begin();
  server.setNoDelay(true);

  Serial.print("# Rede Wi-Fi ativa: ");
  Serial.print(AP_SSID);
  Serial.print(" | IP: ");
  Serial.print(WiFi.softAPIP());
  Serial.print(" | Porta: ");
  Serial.println(TCP_PORT);

  windowStartMs = millis();
}

void loop() {
  if (!client || !client.connected()) {
    WiFiClient newClient = server.available();
    if (newClient) {
      client = newClient;
      client.setNoDelay(true);
      client.println("# Conectado ao ESP32 (Andador)");
      client.println("# t_ms,ax_g,ay_g,az_g,wx_rads,wy_rads,wz_rads,|a|_g,y_filt_g,passo");
    }
  }

  static uint32_t nextSample = 0;
  uint32_t now = millis();
  if ((int32_t)(now - nextSample) < 0) return;
  nextSample = now + SAMPLE_PERIOD_MS;

  int16_t raw[6];
  if (!readRaw(raw)) {
    emitLine("# Erro de leitura do IMU");
    return;
  }

  Z6 z = convert(raw);
  float accMag;
  bool step = detectStep(z, now, accMag);
  updateCadence(now);

  if (PRINT_RAW_CSV) {
    char row[200];
    snprintf(row, sizeof(row),
             "%lu,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f,%d",
             (unsigned long)now, z.ax, z.ay, z.az, z.wx, z.wy, z.wz,
             accMag, yFilt, step ? 1 : 0);
    emitLine(String(row));
  }

  if (step) {
    char msg[160];
    snprintf(msg, sizeof(msg),
             "# PASSO #%lu | intervalo=%.2f s | cadencia inst.=%.1f passos/min",
             (unsigned long)stepCount, lastStepInterval, cadenceInst);
    emitLine(String(msg));
  }
}
