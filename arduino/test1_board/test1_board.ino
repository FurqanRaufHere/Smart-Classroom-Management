// Test 1: Board + USB + red status LED (D13)
// Wiring: red LED long leg (+) -> D13, short leg (-) -> 220 ohm -> GND.
// Expected: the red LED (and the tiny on-board "L" LED) blink once per second,
// and the Serial Monitor (9600 baud) prints "tick 1", "tick 2", ...

const int STATUS_LED_PIN = 13;
unsigned long count = 0;

void setup() {
  pinMode(STATUS_LED_PIN, OUTPUT);
  Serial.begin(9600);
  Serial.println("Test 1: board is alive");
}

void loop() {
  digitalWrite(STATUS_LED_PIN, HIGH);
  delay(500);
  digitalWrite(STATUS_LED_PIN, LOW);
  delay(500);
  count++;
  Serial.print("tick ");
  Serial.println(count);
}
