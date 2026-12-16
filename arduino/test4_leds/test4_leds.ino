// Test 4: the two white "classroom light" LEDs on D9
// Wiring (do this twice, once per LED, both from the same pin):
//   D9 -> LED long leg (+) ; LED short leg (-) -> 220 ohm -> GND
// Expected: both LEDs ON for 2 s, OFF for 2 s, then they fade up and down
// (D9 supports PWM, so the fade proves the pin works; the final firmware only uses ON/OFF).

const int LIGHT_PIN = 9;

void setup() {
  pinMode(LIGHT_PIN, OUTPUT);
  Serial.begin(9600);
  Serial.println("Test 4: classroom lights (LEDs on D9)");
}

void loop() {
  Serial.println("Lights ON");
  digitalWrite(LIGHT_PIN, HIGH);
  delay(2000);

  Serial.println("Lights OFF");
  digitalWrite(LIGHT_PIN, LOW);
  delay(2000);

  Serial.println("Fade");
  for (int b = 0; b <= 255; b += 5) { analogWrite(LIGHT_PIN, b); delay(15); }
  for (int b = 255; b >= 0; b -= 5) { analogWrite(LIGHT_PIN, b); delay(15); }
  digitalWrite(LIGHT_PIN, LOW);
  delay(1000);
}
