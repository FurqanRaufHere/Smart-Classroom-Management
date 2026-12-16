// Test 2: LDR light sensor on A0 (voltage divider)
// Wiring: 5V -> LDR -> A0 ; A0 -> 10k resistor -> GND
// Expected: a number from 0 to 1023, printed twice per second.
//   Bright room  -> HIGH number (e.g. 600-900)
//   Cover the LDR with your finger -> LOW number (e.g. 50-300)
// Write down both values: you will use them to calibrate the dark/bright thresholds.

const int LDR_PIN = A0;

void setup() {
  Serial.begin(9600);
  Serial.println("Test 2: LDR. Cover and uncover the sensor.");
}

void loop() {
  int ldr = analogRead(LDR_PIN);
  Serial.print("LDR = ");
  Serial.print(ldr);
  Serial.println(ldr < 400 ? "  -> DARK" : (ldr > 450 ? "  -> BRIGHT" : "  -> (in between)"));
  delay(500);
}
