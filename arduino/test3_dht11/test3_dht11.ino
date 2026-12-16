// Test 3: DHT11 temperature + humidity on D2
// Needs library: "DHT sensor library" by Adafruit (install it from Library Manager,
// and click "Install all" so "Adafruit Unified Sensor" is installed too).
// Wiring (3-pin module): + -> 5V, - -> GND, OUT/S -> D2
// Wiring (bare 4-pin sensor, grille facing you, pins down, left to right):
//   pin1 VCC -> 5V, pin2 DATA -> D2, pin3 not used, pin4 GND -> GND,
//   and a 10k resistor between pin1 (VCC) and pin2 (DATA).
// Expected: temperature (C) and humidity (%) every 2 seconds.
// Hold the sensor between your fingers for ~30 s: temperature should rise.

#include <DHT.h>

const int DHT_PIN = 2;
DHT dht(DHT_PIN, DHT11);

void setup() {
  Serial.begin(9600);
  dht.begin();
  Serial.println("Test 3: DHT11. First reading in 2 seconds...");
}

void loop() {
  delay(2000);  // DHT11 can only be read about once per second
  float hum = dht.readHumidity();
  float temp = dht.readTemperature();  // Celsius

  if (isnan(hum) || isnan(temp)) {
    Serial.println("Failed to read DHT11! Check wiring, pin D2 and the pull-up resistor.");
    return;
  }
  Serial.print("Temp = ");
  Serial.print(temp, 1);
  Serial.print(" C   Humidity = ");
  Serial.print(hum, 0);
  Serial.println(" %");
}
