#include <Arduino.h>

const uint8_t N = 3;
const char* const ANIMAL_ID[N] = {"african_porcupine", "japanese_macaque", "rock_hyrax"};
const uint8_t BUTTON_PIN[N] = {5, 6, 7};
const uint8_t PATH_PIN[N] = {13, 12, 11};
const uint8_t COMMON_PATH_PIN = 10;
const uint8_t COMMON_EXTENSION = 0;
const uint8_t LAMP_SENSE[N] = {A0, A1, A2};

const uint8_t LED_ON = HIGH;
const uint8_t LED_OFF = LOW;
const unsigned long STEP_MS = 600;
const unsigned long HOLD_MS = 10000;
const unsigned long DEBOUNCE_MS = 30;
const unsigned long REPEAT_GUARD_MS = 800;

int8_t active = -1;
unsigned long startedAt = 0;

uint8_t stableLevel[N];
uint8_t lastRaw[N];
unsigned long changedAt[N];
unsigned long lastSent[N];

void sendButton(uint8_t i) {
  Serial.print(F("{\"event\":\"button\",\"id\":\""));
  Serial.print(ANIMAL_ID[i]);
  Serial.print(F("\",\"g\":"));
  Serial.print(digitalRead(LAMP_SENSE[i]) == HIGH ? 1 : 0);
  Serial.println(F("}"));
}

bool pressedNow(uint8_t i, unsigned long now) {
  uint8_t r = digitalRead(BUTTON_PIN[i]);
  if (r != lastRaw[i]) {
    lastRaw[i] = r;
    changedAt[i] = now;
  }
  if (now - changedAt[i] < DEBOUNCE_MS || r == stableLevel[i]) return false;
  stableLevel[i] = r;
  return r == LOW;
}

void drawPath(unsigned long now) {
  if (active >= 0 && now - startedAt >= HOLD_MS) active = -1;
  if (active < 0) {
    digitalWrite(COMMON_PATH_PIN, LED_OFF);
    for (uint8_t i = 0; i < N; i++) digitalWrite(PATH_PIN[i], LED_OFF);
    return;
  }
  unsigned long t = now - startedAt;
  digitalWrite(COMMON_PATH_PIN, LED_ON);
  for (uint8_t i = 0; i < N; i++) {
    bool on;
    if (i == COMMON_EXTENSION) on = t >= STEP_MS;
    else on = (i == active) && t >= 2 * STEP_MS;
    digitalWrite(PATH_PIN[i], on ? LED_ON : LED_OFF);
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(COMMON_PATH_PIN, OUTPUT);
  digitalWrite(COMMON_PATH_PIN, LED_OFF);
  for (uint8_t i = 0; i < N; i++) {
    pinMode(BUTTON_PIN[i], INPUT_PULLUP);
    pinMode(LAMP_SENSE[i], INPUT);
    pinMode(PATH_PIN[i], OUTPUT);
    digitalWrite(PATH_PIN[i], LED_OFF);
  }
  delay(5);
  for (uint8_t i = 0; i < N; i++) {
    lastRaw[i] = digitalRead(BUTTON_PIN[i]);
    stableLevel[i] = lastRaw[i];
    changedAt[i] = 0;
    lastSent[i] = 0;
  }
  Serial.println(F("{\"event\":\"ready\",\"board\":\"B\",\"fw\":\"spot-board-b-1203\"}"));
}

void loop() {
  unsigned long now = millis();
  for (uint8_t i = 0; i < N; i++) {
    if (pressedNow(i, now) && now - lastSent[i] >= REPEAT_GUARD_MS) {
      lastSent[i] = now;
      bool extensionOn = active >= 0 && now - startedAt >= STEP_MS;
      active = i;
      startedAt = extensionOn ? now - STEP_MS : now;
      sendButton(i);
    }
  }
  drawPath(now);
}