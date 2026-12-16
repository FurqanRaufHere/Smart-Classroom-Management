/*
  Smart Classroom Management - Arduino Uno firmware
  AI-316 AIPDD semester project, Air University

  What it does
  ------------
  1. Every 1 second, sends one JSON line over USB serial (9600 baud), e.g.
       {"ldr":312,"temp":29.1,"hum":54,"light":0,"fan":0,"hb":1}
     temp/hum are null if the DHT11 read failed (Python discards those).
  2. Accepts one command per line (newline-terminated) from Python:
       L1 = lights on    L0 = lights off
       F1 = fan on       F0 = fan off
       H  = heartbeat only (no reply)
     L/F commands are answered with an ACK line, e.g.
       {"ack":"L1","light":1,"fan":0}
     Unknown commands get {"err":"unknown","cmd":"..."}
  3. Safety: every received command counts as a heartbeat. If nothing arrives
     for 5 seconds, both devices are switched OFF and the red status LED turns ON,
     and {"event":"heartbeat_lost"} is sent once. The next command clears it
     ({"event":"heartbeat_ok"}).

  Pins
  ----
  A0  LDR divider (5V - LDR - A0 - 10k - GND), higher value = brighter
  D2  DHT11 data
  D6  fan, via 1k -> 2N2222 base (1N4007 flyback across fan)
  D9  2 white LEDs (each with its own 220 ohm) = classroom lights
  D13 red status LED (ON = no heartbeat from Python)

  Library: "DHT sensor library" by Adafruit (+ "Adafruit Unified Sensor").
*/

#include <DHT.h>

// ---------- pins ----------
const uint8_t LDR_PIN        = A0;
const uint8_t DHT_PIN        = 2;
const uint8_t FAN_PIN        = 6;
const uint8_t LIGHT_PIN      = 9;
const uint8_t STATUS_LED_PIN = 13;

// ---------- timing ----------
const unsigned long SENSOR_INTERVAL_MS   = 1000;  // send readings every 1 s
const unsigned long HEARTBEAT_TIMEOUT_MS = 5000;  // failsafe after 5 s of silence
const unsigned long BLINK_HALF_PERIOD_MS = 500;

// ---------- state ----------
DHT dht(DHT_PIN, DHT11);

bool lightOn = false;
bool fanOn   = false;
bool heartbeatOk = false;            // false at boot until Python talks to us

unsigned long lastSensorMs    = 0;
unsigned long lastHeartbeatMs = 0;

char cmdBuf[16];
uint8_t cmdLen = 0;

// ---------- helpers ----------
void setLight(bool on) {
  lightOn = on;
  digitalWrite(LIGHT_PIN, on ? HIGH : LOW);
}

void setFan(bool on) {
  fanOn = on;
  digitalWrite(FAN_PIN, on ? HIGH : LOW);
}

void allOff() {
  setLight(false);
  setFan(false);
}

void sendReadings() {
  int ldr = analogRead(LDR_PIN);
  float temp = dht.readTemperature();   // Celsius, NAN on failure
  float hum  = dht.readHumidity();      // %, NAN on failure

  Serial.print(F("{\"ldr\":"));
  Serial.print(ldr);

  Serial.print(F(",\"temp\":"));
  if (isnan(temp)) Serial.print(F("null"));
  else             Serial.print(temp, 1);

  Serial.print(F(",\"hum\":"));
  if (isnan(hum)) Serial.print(F("null"));
  else            Serial.print(hum, 0);

  Serial.print(F(",\"light\":"));
  Serial.print(lightOn ? 1 : 0);
  Serial.print(F(",\"fan\":"));
  Serial.print(fanOn ? 1 : 0);
  Serial.print(F(",\"hb\":"));
  Serial.print(heartbeatOk ? 1 : 0);
  Serial.println(F("}"));
}

void sendAck(const char *cmd) {
  Serial.print(F("{\"ack\":\""));
  Serial.print(cmd);
  Serial.print(F("\",\"light\":"));
  Serial.print(lightOn ? 1 : 0);
  Serial.print(F(",\"fan\":"));
  Serial.print(fanOn ? 1 : 0);
  Serial.println(F("}"));
}

void handleCommand(char *cmd) {
  // any line from Python proves it is alive
  lastHeartbeatMs = millis();
  if (!heartbeatOk) {
    heartbeatOk = true;
    Serial.println(F("{\"event\":\"heartbeat_ok\"}"));
  }

  if      (strcmp(cmd, "L1") == 0) { setLight(true);  sendAck(cmd); }
  else if (strcmp(cmd, "L0") == 0) { setLight(false); sendAck(cmd); }
  else if (strcmp(cmd, "F1") == 0) { setFan(true);    sendAck(cmd); }
  else if (strcmp(cmd, "F0") == 0) { setFan(false);   sendAck(cmd); }
  else if (strcmp(cmd, "H")  == 0) { /* heartbeat only, no reply */ }
  else {
    Serial.print(F("{\"err\":\"unknown\",\"cmd\":\""));
    Serial.print(cmd);
    Serial.println(F("\"}"));
  }
}

// Reads characters without blocking; runs handleCommand() on each full line.
void readSerial() {
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == '\n' || c == '\r') {
      if (cmdLen > 0) {
        cmdBuf[cmdLen] = '\0';
        handleCommand(cmdBuf);
        cmdLen = 0;
      }
    } else if (cmdLen < sizeof(cmdBuf) - 1) {
      cmdBuf[cmdLen++] = toupper(c);
    } else {
      cmdLen = 0;  // line too long: drop it
    }
  }
}

void checkHeartbeat() {
  if (heartbeatOk && millis() - lastHeartbeatMs > HEARTBEAT_TIMEOUT_MS) {
    heartbeatOk = false;
    allOff();
    digitalWrite(STATUS_LED_PIN, HIGH);
    Serial.println(F("{\"event\":\"heartbeat_lost\"}"));
  }
}

void updateStatusLed() {
  if (heartbeatOk) {
    bool on = (millis() / BLINK_HALF_PERIOD_MS) % 2 == 0;
    digitalWrite(STATUS_LED_PIN, on ? HIGH : LOW);
  } else {
    digitalWrite(STATUS_LED_PIN, HIGH);
  }
}

// ---------- main ----------
void setup() {
  pinMode(LIGHT_PIN, OUTPUT);
  pinMode(FAN_PIN, OUTPUT);
  pinMode(STATUS_LED_PIN, OUTPUT);
  allOff();
  digitalWrite(STATUS_LED_PIN, HIGH);   // red ON until Python connects

  Serial.begin(9600);
  dht.begin();
  Serial.println(F("{\"event\":\"boot\",\"fw\":\"smart_classroom 1.1\"}"));
}

void loop() {
  readSerial();
  checkHeartbeat();
  updateStatusLed();

  unsigned long now = millis();
  if (now - lastSensorMs >= SENSOR_INTERVAL_MS) {
    lastSensorMs = now;
    sendReadings();
  }
}
