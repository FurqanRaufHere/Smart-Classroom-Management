// Test 5: 5V DC fan on D6 through a 2N2222 transistor
// Wiring (see docs/WEEK1_GUIDE.md for the picture-in-words):
//   D6 -> 1k resistor -> transistor BASE
//   transistor EMITTER -> GND
//   transistor COLLECTOR -> fan BLACK (-) wire
//   fan RED (+) wire -> 5V
//   1N4007 diode across the fan: striped end (cathode) -> 5V side, other end -> collector side
// NEVER connect the fan straight to D6: the pin cannot supply enough current.
// Expected: fan spins for 3 s, stops for 3 s, repeat.

const int FAN_PIN = 6;

void setup() {
  pinMode(FAN_PIN, OUTPUT);
  digitalWrite(FAN_PIN, LOW);
  Serial.begin(9600);
  Serial.println("Test 5: fan on D6 via 2N2222");
}

void loop() {
  Serial.println("Fan ON");
  digitalWrite(FAN_PIN, HIGH);
  delay(3000);

  Serial.println("Fan OFF");
  digitalWrite(FAN_PIN, LOW);
  delay(3000);
}
