// 피지컬 맵 포큐파인 LED
// live_camera.py가 시리얼로 '1'(보임) / '0'(안 보임)을 보내면 LED를 켜고 끔
// 기존 피지컬 맵 스케치에 합칠 때는 loop() 안의 if문만 옮기면 됨

const int PORCUPINE_LED = 6;   // 포큐파인 위치의 5mm LED 핀 (실제 배선에 맞게 변경)

void setup() {
  Serial.begin(9600);
  pinMode(PORCUPINE_LED, OUTPUT);
  digitalWrite(PORCUPINE_LED, LOW);
}

void loop() {
  if (Serial.available() > 0) {
    char c = Serial.read();
    if (c == '1') digitalWrite(PORCUPINE_LED, HIGH);
    if (c == '0') digitalWrite(PORCUPINE_LED, LOW);
  }
}
