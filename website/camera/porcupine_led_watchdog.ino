// Uno D6 -> 220-330 ohm resistor -> LED long leg; LED short leg -> GND.
// Matches Python's 9600 baud, '1' / '0'. Loss of heartbeat turns LED off.
const byte LED_PIN=6;
unsigned long lastSignal=0;
void setup(){Serial.begin(9600);pinMode(LED_PIN,OUTPUT);digitalWrite(LED_PIN,LOW);}
void loop(){
 while(Serial.available()){
  char c=Serial.read();
  if(c=='1'||c=='0'){lastSignal=millis();digitalWrite(LED_PIN,c=='1'?HIGH:LOW);}
 }
 if(millis()-lastSignal>120000UL)digitalWrite(LED_PIN,LOW);
}
