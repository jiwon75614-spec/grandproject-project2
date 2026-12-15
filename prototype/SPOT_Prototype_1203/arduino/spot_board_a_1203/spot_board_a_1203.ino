#include <Arduino.h>
#include <string.h>
#include <stdlib.h>
#include <math.h>

const uint8_t N = 3;
const char* const ANIMAL_ID[N] = {"african_porcupine", "rock_hyrax", "japanese_macaque"};
const char* const ID_KEY[N] = {"\"id\":\"african_porcupine\"", "\"id\":\"rock_hyrax\"", "\"id\":\"japanese_macaque\""};

const uint8_t TOGGLE_PIN[N] = {13, 2, 3};
const uint8_t RED_PIN[N] = {4, 7, 10};
const uint8_t GREEN_PIN[N] = {5, 9, 11};
const uint8_t BLUE_PIN[N] = {6, 8, 12};

const uint8_t REST_LEVEL[N] = {LOW, HIGH, LOW};
const uint8_t LED_ON = HIGH;
const uint8_t LED_OFF = LOW;

const uint8_t FULL = 32;
const unsigned long SHOW_MS = 10000;
const unsigned long BLINK_ON_MS = 500;
const unsigned long BLINK_OFF_MS = 250;
const unsigned long LINK_TIMEOUT_MS = 15000;
const unsigned long DEBOUNCE_MS = 30;
const unsigned long REPORT_MS = 3000;

const uint8_t STOPS = 4;
const uint8_t STOP_PCT[STOPS] = {0, 55, 75, 100};
const uint16_t STOP_HUE[STOPS] = {360, 334, 280, 240};
const float GAMMA = 2.2;

enum Seen : uint8_t { SEEN_UNKNOWN, SEEN_VISIBLE, SEEN_INVISIBLE };

uint8_t pwmPin[N * 3];
volatile uint8_t duty[N * 3];

Seen seen[N] = {SEEN_UNKNOWN, SEEN_UNKNOWN, SEEN_UNKNOWN};
bool heard[N] = {false, false, false};
unsigned long lastHeard[N] = {0, 0, 0};

bool rest[N];
uint8_t lastRead[N];
unsigned long changedAt[N];

int8_t pct[N] = {-1, -1, -1};
uint8_t probRgb[N][3];
unsigned long shownAt[N] = {0, 0, 0};
unsigned long lastReport = 0;

char line[96];
uint8_t len = 0;
bool tooLong = false;

ISR(TIMER2_COMPA_vect) {
  static uint8_t phase = 0;
  phase = (phase + 1) & (FULL - 1);
  for (uint8_t k = 0; k < N * 3; k++) {
    uint8_t d = duty[k];
    if (phase == 0) digitalWrite(pwmPin[k], d ? LED_ON : LED_OFF);
    else if (phase == d) digitalWrite(pwmPin[k], LED_OFF);
  }
}

void startPwm() {
  noInterrupts();
  TCCR2A = _BV(WGM21);
  TCCR2B = _BV(CS22);
  OCR2A = 62;
  TCNT2 = 0;
  TIMSK2 = _BV(OCIE2A);
  interrupts();
}

void setColor(uint8_t i, uint8_t r, uint8_t g, uint8_t b) {
  duty[i * 3] = r;
  duty[i * 3 + 1] = g;
  duty[i * 3 + 2] = b;
}

uint8_t gammaLevel(float x) {
  if (x <= 0) return 0;
  if (x >= 1) return FULL;
  return (uint8_t)(pow(x, GAMMA) * FULL + 0.5);
}

void probabilityRgb(uint8_t p, uint8_t* rgb) {
  uint8_t s = 0;
  while (s < STOPS - 2 && p > STOP_PCT[s + 1]) s++;
  float t = (float)(p - STOP_PCT[s]) / (STOP_PCT[s + 1] - STOP_PCT[s]);
  float h = STOP_HUE[s] + ((float)STOP_HUE[s + 1] - (float)STOP_HUE[s]) * t;
  if (h >= 300) {
    rgb[0] = FULL;
    rgb[2] = gammaLevel((360 - h) / 60);
  } else {
    rgb[0] = gammaLevel((h - 240) / 60);
    rgb[2] = FULL;
  }
  rgb[1] = 0;
}

void sendToggle(uint8_t i) {
  Serial.print(F("{\"event\":\"toggle\",\"id\":\""));
  Serial.print(ANIMAL_ID[i]);
  Serial.print(F("\",\"open\":"));
  Serial.print(rest[i] ? F("false") : F("true"));
  Serial.println(F("}"));
}

void handleLine(const char* s, unsigned long now) {
  int8_t k = -1;
  for (uint8_t i = 0; i < N; i++) {
    if (strstr(s, ID_KEY[i])) k = i;
  }
  if (k < 0) return;

  const char* p = strstr(s, "\"pct\":");
  if (p) {
    int v = atoi(p + 6);
    if (v >= 0 && v <= 100 && !rest[k]) {
      pct[k] = v;
      probabilityRgb(v, probRgb[k]);
      shownAt[k] = now;
    } else {
      pct[k] = -1;
    }
    return;
  }
  if (strstr(s, "\"state\":\"VISIBLE\"")) seen[k] = SEEN_VISIBLE;
  else if (strstr(s, "\"state\":\"INVISIBLE\"")) seen[k] = SEEN_INVISIBLE;
  else if (strstr(s, "\"state\":")) seen[k] = SEEN_UNKNOWN;
  else return;
  heard[k] = true;
  lastHeard[k] = now;
}

void readSerial(unsigned long now) {
  while (Serial.available() > 0) {
    char c = Serial.read();
    if (c == '\r' || c == ' ' || c == '\t') continue;
    if (c == '\n') {
      if (!tooLong && len > 0) {
        line[len] = 0;
        handleLine(line, now);
      }
      len = 0;
      tooLong = false;
    } else if (len + 1 < (int)sizeof(line)) {
      line[len++] = c;
    } else {
      tooLong = true;
    }
  }
}

void readToggles(unsigned long now) {
  for (uint8_t i = 0; i < N; i++) {
    uint8_t r = digitalRead(TOGGLE_PIN[i]);
    if (r != lastRead[i]) {
      lastRead[i] = r;
      changedAt[i] = now;
    }
    if (now - changedAt[i] < DEBOUNCE_MS) continue;
    bool isRest = (r == REST_LEVEL[i]);
    if (isRest != rest[i]) {
      rest[i] = isRest;
      if (isRest) pct[i] = -1;
      sendToggle(i);
    }
  }
}

void probabilityColor(uint8_t i, unsigned long now) {
  unsigned long t = (now - shownAt[i]) % (BLINK_ON_MS + BLINK_OFF_MS);
  if (t >= BLINK_ON_MS) {
    setColor(i, 0, 0, 0);
    return;
  }
  setColor(i, probRgb[i][0], probRgb[i][1], probRgb[i][2]);
}

void render(unsigned long now) {
  for (uint8_t i = 0; i < N; i++) {
    if (rest[i]) {
      setColor(i, 0, 0, 0);
      continue;
    }
    if (pct[i] >= 0) {
      if (now - shownAt[i] < SHOW_MS) {
        probabilityColor(i, now);
        continue;
      }
      pct[i] = -1;
    }
    Seen s = (heard[i] && now - lastHeard[i] < LINK_TIMEOUT_MS) ? seen[i] : SEEN_UNKNOWN;
    if (s == SEEN_VISIBLE) setColor(i, 0, FULL, 0);
    else if (s == SEEN_INVISIBLE) setColor(i, FULL, 0, 0);
    else setColor(i, FULL, FULL, 0);
  }
}

void setup() {
  Serial.begin(115200);
  for (uint8_t i = 0; i < N; i++) {
    pinMode(TOGGLE_PIN[i], INPUT_PULLUP);
    pwmPin[i * 3] = RED_PIN[i];
    pwmPin[i * 3 + 1] = GREEN_PIN[i];
    pwmPin[i * 3 + 2] = BLUE_PIN[i];
    for (uint8_t c = 0; c < 3; c++) {
      pinMode(pwmPin[i * 3 + c], OUTPUT);
      digitalWrite(pwmPin[i * 3 + c], LED_OFF);
      duty[i * 3 + c] = 0;
    }
  }
  delay(5);
  for (uint8_t i = 0; i < N; i++) {
    lastRead[i] = digitalRead(TOGGLE_PIN[i]);
    changedAt[i] = 0;
    rest[i] = (lastRead[i] == REST_LEVEL[i]);
  }
  startPwm();
  Serial.println(F("{\"event\":\"ready\",\"board\":\"A\",\"fw\":\"spot-board-a-1207\"}"));
  for (uint8_t i = 0; i < N; i++) sendToggle(i);
}

void loop() {
  unsigned long now = millis();
  readSerial(now);
  readToggles(now);
  render(now);
  if (now - lastReport >= REPORT_MS) {
    lastReport = now;
    for (uint8_t i = 0; i < N; i++) sendToggle(i);
  }
}
