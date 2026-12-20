// GPIO dinyatakan di Robot.ino dari dosen; cocokkan dengan unit sebelum upload.
constexpr int LEFT_IN1 = 22, LEFT_IN2 = 23, LEFT_PWM = 21;
constexpr int RIGHT_IN1 = 17, RIGHT_IN2 = 18, RIGHT_PWM = 16;
constexpr int LEFT_CHANNEL = 0, RIGHT_CHANNEL = 1;
// Level 5 matches Robot.ino for the bench comparison; lower levels stay unchanged.
constexpr uint8_t DUTY[] = {0, 85, 100, 115, 130, 215};
constexpr unsigned long WATCHDOG_MS = 350;
unsigned long lastCommand = 0, lastHello = 0, lastRamp = 0;
uint8_t targetLeft = 0, targetRight = 0, actualLeft = 0, actualRight = 0;
bool armed = false;
char line[5];
size_t used = 0;
bool invalid = false;

void stop() {
  armed = false;
  targetLeft = targetRight = actualLeft = actualRight = 0;
  ledcWrite(LEFT_CHANNEL, 0);
  ledcWrite(RIGHT_CHANNEL, 0);
}

void command() {
  if (!invalid && used == 1 && line[0] == 'A') {
    stop();
    armed = true;
    lastCommand = millis();
    Serial.println("ARMED");
  } else if (!invalid && armed && used == 3 && line[0] == 'W' &&
             line[1] >= 'A' && line[1] <= 'F' && line[2] >= 'A' && line[2] <= 'F') {
    targetLeft = DUTY[line[1] - 'A'];
    targetRight = DUTY[line[2] - 'A'];
    lastCommand = millis();
  } else {
    stop();
  }
}

void setup() {
  pinMode(LEFT_PWM, OUTPUT);
  pinMode(RIGHT_PWM, OUTPUT);
  digitalWrite(LEFT_PWM, LOW);
  digitalWrite(RIGHT_PWM, LOW);
  pinMode(LEFT_IN1, OUTPUT);
  pinMode(LEFT_IN2, OUTPUT);
  pinMode(RIGHT_IN1, OUTPUT);
  pinMode(RIGHT_IN2, OUTPUT);
  ledcSetup(LEFT_CHANNEL, 30000, 8);
  ledcSetup(RIGHT_CHANNEL, 30000, 8);
  ledcAttachPin(LEFT_PWM, LEFT_CHANNEL);
  ledcAttachPin(RIGHT_PWM, RIGHT_CHANNEL);
  stop();
  digitalWrite(LEFT_IN1, HIGH);
  digitalWrite(LEFT_IN2, LOW);
  digitalWrite(RIGHT_IN1, HIGH);
  digitalWrite(RIGHT_IN2, LOW);
  Serial.begin(115200);
}

void loop() {
  const unsigned long now = millis();
  if (armed && now - lastCommand >= WATCHDOG_MS) {
    stop();
    used = 0;
    invalid = false;
  }
  for (int i = 0; i < 32 && Serial.available(); ++i) {
    const char c = Serial.read();
    if (c == '\n') {
      command();
      used = 0;
      invalid = false;
    } else if (used < sizeof(line)) {
      line[used++] = c;
    } else {
      invalid = true;
    }
  }
  if (actualLeft > targetLeft) actualLeft = targetLeft;
  if (actualRight > targetRight) actualRight = targetRight;
  if (now - lastRamp >= 20) {
    lastRamp = now;
    if (actualLeft < targetLeft) actualLeft = min(actualLeft + 8, int(targetLeft));
    if (actualRight < targetRight) actualRight = min(actualRight + 8, int(targetRight));
  }
  ledcWrite(LEFT_CHANNEL, actualLeft);
  ledcWrite(RIGHT_CHANNEL, actualRight);
  if (!armed && now - lastHello >= 200) {
    lastHello = now;
    Serial.println("ROBOT_RODA_V1");
  }
}
