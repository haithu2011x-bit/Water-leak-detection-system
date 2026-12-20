#include <Arduino.h>
#include <esp_system.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>

constexpr char DEVICE_ID[] = "water-node-01";
constexpr uint32_t SERIAL_BAUD = 115200;
constexpr uint32_t SAMPLE_INTERVAL_MS = 1000;

constexpr uint8_t PIN_FLOW_MAIN = 25;
constexpr uint8_t PIN_FLOW_Z1   = 26;
constexpr uint8_t PIN_FLOW_Z2   = 27;

constexpr bool CALIBRATION_MODE = false;
constexpr float PULSES_PER_LITER_MAIN = 5224.697f;
constexpr float PULSES_PER_LITER_Z1   = 5144.667f;
constexpr float PULSES_PER_LITER_Z2   = 4625.556f;

constexpr uint32_t MIN_PULSE_INTERVAL_US = 1500;

portMUX_TYPE flowMux = portMUX_INITIALIZER_UNLOCKED;

volatile uint32_t winMain = 0;
volatile uint32_t winZ1   = 0;
volatile uint32_t winZ2   = 0;

volatile uint32_t totalMain = 0;
volatile uint32_t totalZ1   = 0;
volatile uint32_t totalZ2   = 0;

volatile uint32_t lastMainUs = 0;
volatile uint32_t lastZ1Us   = 0;
volatile uint32_t lastZ2Us   = 0;

char bootId[17] = {0};
uint32_t seq = 0;
uint32_t lastSampleMs = 0;
bool calibrationValid = false;

void IRAM_ATTR pulseMainISR() {
  const uint32_t nowUs = micros();
  portENTER_CRITICAL_ISR(&flowMux);
  if (static_cast<uint32_t>(nowUs - lastMainUs) >= MIN_PULSE_INTERVAL_US) {
    lastMainUs = nowUs;
    ++winMain;
    ++totalMain;
  }
  portEXIT_CRITICAL_ISR(&flowMux);
}

void IRAM_ATTR pulseZ1ISR() {
  const uint32_t nowUs = micros();
  portENTER_CRITICAL_ISR(&flowMux);
  if (static_cast<uint32_t>(nowUs - lastZ1Us) >= MIN_PULSE_INTERVAL_US) {
    lastZ1Us = nowUs;
    ++winZ1;
    ++totalZ1;
  }
  portEXIT_CRITICAL_ISR(&flowMux);
}

void IRAM_ATTR pulseZ2ISR() {
  const uint32_t nowUs = micros();
  portENTER_CRITICAL_ISR(&flowMux);
  if (static_cast<uint32_t>(nowUs - lastZ2Us) >= MIN_PULSE_INTERVAL_US) {
    lastZ2Us = nowUs;
    ++winZ2;
    ++totalZ2;
  }
  portEXIT_CRITICAL_ISR(&flowMux);
}

void generateBootId() {
  const uint32_t hi = esp_random();
  const uint32_t lo = esp_random();
  snprintf(
      bootId,
      sizeof(bootId),
      "%08lx%08lx",
      static_cast<unsigned long>(hi),
      static_cast<unsigned long>(lo));
}

void resetCounters() {
  portENTER_CRITICAL(&flowMux);
  winMain = 0;
  winZ1 = 0;
  winZ2 = 0;
  totalMain = 0;
  totalZ1 = 0;
  totalZ2 = 0;
  lastMainUs = 0;
  lastZ1Us = 0;
  lastZ2Us = 0;
  portEXIT_CRITICAL(&flowMux);
}

bool hasValidCalibration() {
  return PULSES_PER_LITER_MAIN > 0.0f &&
         PULSES_PER_LITER_Z1 > 0.0f &&
         PULSES_PER_LITER_Z2 > 0.0f;
}

float pulsesToLpm(uint32_t pulses, float pulsesPerLiter, float dtSec) {
  if (pulses == 0 || pulsesPerLiter <= 0.0f || dtSec <= 0.0f) {
    return 0.0f;
  }
  const float lpm = (static_cast<float>(pulses) / pulsesPerLiter) * (60.0f / dtSec);
  if (!isfinite(lpm) || lpm < 0.0f) {
    return 0.0f;
  }
  return lpm;
}

void handleCalibrationSerialCommands() {
  while (Serial.available() > 0) {
    const int ch = Serial.read();
    if (ch == 'r' || ch == 'R') {
      resetCounters();
      Serial.println("RESET: pulse counters cleared.");
    }
  }
}

void setup() {
  Serial.begin(SERIAL_BAUD);
  delay(1000);

  generateBootId();
  calibrationValid = hasValidCalibration();

  pinMode(PIN_FLOW_MAIN, INPUT);
  pinMode(PIN_FLOW_Z1, INPUT);
  pinMode(PIN_FLOW_Z2, INPUT);

  attachInterrupt(digitalPinToInterrupt(PIN_FLOW_MAIN), pulseMainISR, FALLING);
  attachInterrupt(digitalPinToInterrupt(PIN_FLOW_Z1), pulseZ1ISR, FALLING);
  attachInterrupt(digitalPinToInterrupt(PIN_FLOW_Z2), pulseZ2ISR, FALLING);

  if (CALIBRATION_MODE) {
    Serial.println("CALIBRATION MODE: gui 'r' de reset tong xung ve 0.");
  } else if (!calibrationValid) {
    Serial.println("ERROR: PULSES_PER_LITER_* phai > 0 khi CALIBRATION_MODE = false.");
  } else {
    Serial.println("USB SERIAL: JSON telemetry each second at 115200 baud.");
  }

  lastSampleMs = millis();
}

void loop() {
  if (CALIBRATION_MODE) {
    handleCalibrationSerialCommands();
  }

  const uint32_t nowMs = millis();
  const uint32_t elapsedMs = static_cast<uint32_t>(nowMs - lastSampleMs);
  if (elapsedMs < SAMPLE_INTERVAL_MS) {
    return;
  }
  lastSampleMs = nowMs;

  uint32_t pMain = 0;
  uint32_t pZ1   = 0;
  uint32_t pZ2   = 0;
  uint32_t tMain = 0;
  uint32_t tZ1   = 0;
  uint32_t tZ2   = 0;

  portENTER_CRITICAL(&flowMux);
  pMain = winMain;
  pZ1   = winZ1;
  pZ2   = winZ2;
  winMain = 0;
  winZ1   = 0;
  winZ2   = 0;
  tMain = totalMain;
  tZ1   = totalZ1;
  tZ2   = totalZ2;
  portEXIT_CRITICAL(&flowMux);

  if (CALIBRATION_MODE) {
    char line[128];
    snprintf(
        line,
        sizeof(line),
        "TOTAL M=%lu Z1=%lu Z2=%lu | DELTA M=%lu Z1=%lu Z2=%lu",
        static_cast<unsigned long>(tMain),
        static_cast<unsigned long>(tZ1),
        static_cast<unsigned long>(tZ2),
        static_cast<unsigned long>(pMain),
        static_cast<unsigned long>(pZ1),
        static_cast<unsigned long>(pZ2));
    Serial.println(line);
    return;
  }

  if (!calibrationValid) {
    return;
  }

  const float dtSec = static_cast<float>(elapsedMs) / 1000.0f;
  const float flowMain = pulsesToLpm(pMain, PULSES_PER_LITER_MAIN, dtSec);
  const float flowZ1   = pulsesToLpm(pZ1, PULSES_PER_LITER_Z1, dtSec);
  const float flowZ2   = pulsesToLpm(pZ2, PULSES_PER_LITER_Z2, dtSec);

  ++seq;

  char payload[256];
  snprintf(
      payload,
      sizeof(payload),
      "{\"device_id\":\"%s\",\"boot_id\":\"%s\",\"seq\":%lu,\"ts_ms\":%lu,"
      "\"flow_main\":%.3f,\"flow_z1\":%.3f,\"flow_z2\":%.3f}",
      DEVICE_ID,
      bootId,
      static_cast<unsigned long>(seq),
      static_cast<unsigned long>(nowMs),
      flowMain,
      flowZ1,
      flowZ2);
  Serial.println(payload);
}