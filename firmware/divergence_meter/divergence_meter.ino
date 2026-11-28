// Divergence meter firmware. DRAFT: it has not been compiled or run on hardware yet.
//
// Board : ESP32-C3 SuperMini (Arduino core for ESP32 >= 3.x)
// Libs  : FastLED (>= 3.7)
// Wiring: all on the base board (pcb/base.kicad_pcb, picture in docs/img/wiring_base.png).
//         GPIO4 -> 74AHCT1G125 -> 330 R -> tube 1 DI, then DO -> DI from tube to tube.
//         GPIO9 = MODE button (the same pin as the module's BOOT button).
//         GPIO5 / GPIO6 = SDA / SCL on the clock header (not used by this sketch yet).
//
// Modes (MODE button cycles): WORLDLINE (random "x.xxxxxx", re-rolls every few minutes),
//                             CLOCK (HH.MM.SS from NTP), FIXED (1.048596).
#include <FastLED.h>
#include <WiFi.h>
#include <time.h>

#include "tube_map.h"  // generated: SYMBOL_LED[] for this tube PCB

#if __has_include("secrets.h")
#include "secrets.h"  // #define WIFI_SSID "..."  /  #define WIFI_PASS "..."
#endif

constexpr uint8_t NUM_TUBES = 8;
constexpr uint8_t DATA_PIN = 4;
constexpr uint8_t BUTTON_PIN = 9;  // MODE button on the base board (= BOOT on the module)
constexpr uint16_t NUM_LEDS = NUM_TUBES * LEDS_PER_TUBE;
constexpr uint32_t MAX_MILLIAMPS = 1000;  // everything is fed through the module's USB-C: stay well under its limit
const char *TZ_INFO = "CST-8";  // Taiwan

CRGB leds[NUM_LEDS];
CRGB tint(255, 72, 6);  // nixie orange through an RGB LED: tune by eye
uint8_t level[NUM_TUBES][LEDS_PER_TUBE];  // current brightness (crossfade state)
char shown[NUM_TUBES + 1] = "        ";   // what each tube shows right now
char target[NUM_TUBES + 1] = "1.048596";

enum Mode { WORLDLINE, CLOCK, FIXED } mode = WORLDLINE;

// ----------------------------------------------------------------------------- display
int symbolIndex(char c) {
  if (c >= '0' && c <= '9') return c - '0';
  if (c == '.') return 10;
  return -1;  // blank
}

// fade every LED toward its goal; FADE_STEP per frame gives the soft nixie switch
void renderFrame() {
  constexpr uint8_t FADE_STEP = 28;
  for (uint8_t t = 0; t < NUM_TUBES; t++) {
    int s = symbolIndex(shown[t]);
    int on = s < 0 ? -1 : SYMBOL_LED[s];
    for (uint8_t k = 0; k < LEDS_PER_TUBE; k++) {
      uint8_t goal = (k == on) ? 255 : 0;
      uint8_t &l = level[t][k];
      l = goal > l ? min<int>(goal, l + FADE_STEP) : max<int>(goal, l - FADE_STEP);
      CRGB c = tint;
      c.nscale8_video(dim8_video(l));
      leds[t * LEDS_PER_TUBE + k] = c;
    }
  }
  FastLED.show();
}

// "divergence roll": every tube flickers random digits, then settles left to right
uint32_t rollUntil[NUM_TUBES];
bool rolling = false;
void startRoll() {
  uint32_t now = millis();
  for (uint8_t t = 0; t < NUM_TUBES; t++) rollUntil[t] = now + 700 + t * 170 + random(140);
  rolling = true;
}
void updateRoll() {
  static uint32_t next = 0;
  uint32_t now = millis();
  if (!rolling || now < next) return;
  next = now + 45;
  bool any = false;
  for (uint8_t t = 0; t < NUM_TUBES; t++) {
    if (now < rollUntil[t] && target[t] != '.' && target[t] != ' ') {
      shown[t] = '0' + random(10);
      any = true;
    } else {
      shown[t] = target[t];
    }
  }
  rolling = any;
}

void setTarget(const char *s, bool roll) {
  for (uint8_t t = 0; t < NUM_TUBES; t++) target[t] = s[t] ? s[t] : ' ';
  if (roll) startRoll();
  else memcpy(shown, target, NUM_TUBES);
}

void randomWorldline(char *out) {
  // mostly the alpha (0.xxxxxx) and beta (1.xxxxxx) attractor fields
  out[0] = random(100) < 55 ? '0' : '1';
  out[1] = '.';
  for (uint8_t i = 2; i < NUM_TUBES; i++) out[i] = '0' + random(10);
  out[NUM_TUBES] = 0;
}

// ----------------------------------------------------------------------------- setup / loop
void setup() {
  pinMode(BUTTON_PIN, INPUT_PULLUP);
  FastLED.addLeds<WS2812B, DATA_PIN, GRB>(leds, NUM_LEDS);  // SK6812MINI-E speaks the WS2812 protocol
  FastLED.setMaxPowerInVoltsAndMilliamps(5, MAX_MILLIAMPS);
  FastLED.setBrightness(160);
  randomSeed(esp_random());
#ifdef WIFI_SSID
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  configTzTime(TZ_INFO, "pool.ntp.org", "time.stdtime.gov.tw");
#endif
  setTarget("1.048596", true);
}

void loop() {
  static uint32_t lastFrame = 0, lastRoll = 0, lastPress = 0;
  uint32_t now = millis();

  // button: cycle modes (simple debounce)
  if (digitalRead(BUTTON_PIN) == LOW && now - lastPress > 400) {
    lastPress = now;
    mode = Mode((mode + 1) % 3);
    lastRoll = 0;
  }

  if (mode == WORLDLINE && (lastRoll == 0 || now - lastRoll > 5UL * 60 * 1000)) {
    char w[NUM_TUBES + 1];
    randomWorldline(w);
    setTarget(w, true);
    lastRoll = now;
  } else if (mode == CLOCK) {
    struct tm ti;
    if (getLocalTime(&ti, 0)) {
      char c[NUM_TUBES + 1];
      snprintf(c, sizeof c, "%02d.%02d.%02d", ti.tm_hour, ti.tm_min, ti.tm_sec);
      // roll once a minute, otherwise switch cleanly
      if (strncmp(c, target, NUM_TUBES) != 0) setTarget(c, ti.tm_sec == 0);
    }
  } else if (mode == FIXED && lastRoll == 0) {
    setTarget("1.048596", true);
    lastRoll = now;
  }

  updateRoll();
  if (now - lastFrame >= 16) {  // ~60 fps
    lastFrame = now;
    renderFrame();
  }
}
