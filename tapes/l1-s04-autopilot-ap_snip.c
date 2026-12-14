/* ---- AUTOPILOT (closed-loop s=04 pocket farmer) ---- */
static uint8_t ap_pad;
static int ap_on;
static int ap_state, ap_t, ap_step, ap_lastX, ap_stuck, ap_cyc;
static uint8_t ap_expL, ap_expH;
static int ap_success, ap_done;
enum { AP_TAKEOUT=1, AP_TAKEBACK, AP_GOTO_THROW, AP_THROW, AP_RETREAT, AP_WAIT, AP_COLLECT, AP_UNSTICK, AP_SWEEP };
static int ap_orb_at(void) {
  int i;
  for (i = 0; i < 8; i++) if (ram[0x300+i] == 0x8C) return (int)ram[0x348+i];
  return -1;
}
static void autopilot(void) {
  uint8_t X = ram[0x348], s30 = ram[0x30], hp = ram[0x80];
  if (hp == 0) { ap_pad = 0x00; return; }
  if (ram[0x8B] >= 1) {
    if (!ap_success) { ap_success = 1; printf("AP_SUCCESS exp=%02X%02X lives=%02X nmis\n", ram[0x47], ram[0x46], ram[0x31]); }
    ap_pad = 0x00; return;
  }
  ram[0x91]=0x7F; ram[0x92]=0x0F; ram[0x90]=0x04;
  switch (ap_state) {
  case 0: ap_state = AP_TAKEOUT; ap_t = 220; ap_stuck = 0; ap_lastX = X;
  case AP_TAKEOUT:
    if (s30 == 0x00) { ap_state = AP_TAKEBACK; ap_t = 45; ap_step = 450; ap_pad = 0x00; break; }
    if (--ap_t <= 0) { printf("AP CAP takeout X=%02X\n", X); ap_state = AP_UNSTICK; ap_t = 25; ap_pad = 0x80; break; }
    if (X == (uint8_t)ap_lastX) { if (++ap_stuck > 80) { printf("AP STALL X=%02X\n", X); ap_state = AP_UNSTICK; ap_t = 25; ap_stuck = 0; ap_pad = 0x80; break; } }
    else { ap_stuck = 0; ap_lastX = X; }
    ap_pad = 0x40; break;
  case AP_UNSTICK:
    if (--ap_t <= 0) { ap_state = AP_TAKEOUT; ap_t = 220; ap_stuck = 0; ap_lastX = X; }
    ap_pad = 0x80; break;
  case AP_TAKEBACK:
    if (ap_t > 0) { ap_t--; ap_pad = 0x00; break; }
    if (s30 == 0x02) { ap_cyc++; printf("AP cycle %d\n", ap_cyc); ap_state = AP_GOTO_THROW; ap_t = 300; ap_pad = 0x00; break; }
    if (--ap_step <= 0) { printf("AP CAP takeback\n"); ap_state = AP_SWEEP; ap_t = 100; ap_pad = 0x40; break; }
    ap_pad = 0x80; break;
  case AP_SWEEP:
    if (--ap_t <= 0) { ap_state = AP_TAKEBACK; ap_t = 0; ap_step = 450; ap_pad = 0x00; break; }
    ap_pad = 0x40; break;
  case AP_GOTO_THROW: {
    uint8_t b7 = ram[0x3B7];
    if (b7 != 0) { ap_state = AP_RETREAT; ap_pad = 0x00; break; }
    if (--ap_t <= 0) { ap_state = AP_THROW; ap_step = 0; ap_pad = 0x10; break; }
    if (X < 68) { ap_pad = 0x80; break; }
    if (X > 76) { ap_pad = 0x40; break; }
    ap_state = AP_THROW; ap_step = 0; ap_pad = 0x10; break;
  }
  case AP_THROW:
    ap_step++;
    if (ap_step < 5) ap_pad = 0x10;
    else if (ap_step < 10) { ap_pad = 0x12; if (ap_step == 5) printf("AP throw X=%02X\n", X); }
    else { ap_state = AP_RETREAT; printf("AP retreat cyc=%d X=%02X\n", ap_cyc, X); ap_pad = 0x00; }
    break;
  case AP_RETREAT:
    if (X < 38) { ap_pad = 0x80; break; }
    if (X > 40) { ap_pad = 0x40; break; }
    ap_state = AP_WAIT; ap_t = 220; ap_pad = 0x00; break;
  case AP_WAIT:
    if (--ap_t <= 0) { ap_state = AP_COLLECT; ap_t = 250; ap_expL = ram[0x47]; ap_expH = ram[0x46]; }
    ap_pad = 0x00; break;
  case AP_COLLECT: {
    int ox;
    if (ram[0x47] != ap_expL || ram[0x46] != ap_expH) { ap_expL = ram[0x47]; ap_expH = ram[0x46]; printf("AP pickup exp=%02X%02X\n", ram[0x47], ram[0x46]); if (ap_t > 40) ap_t = 40; }
    ox = ap_orb_at();
    if (ox < 0) {
      if (ram[0x306]==0 && ram[0x307]==0 && ram[0x3B7]!=0) { printf("AP dry bail\n"); ap_state = AP_TAKEOUT; ap_t = 220; ap_stuck = 0; ap_lastX = X; ap_pad = 0x00; break; }
      if (--ap_t <= 0) { ap_state = AP_TAKEOUT; ap_t = 220; ap_stuck = 0; ap_lastX = X; }
      ap_pad = 0x00; break;
    }
    if (X < (uint8_t)(ox - 6)) ap_pad = 0x80;
    else if (X > (uint8_t)(ox + 6)) ap_pad = 0x40;
    else ap_pad = 0x00;
    break;
  }
  default: ap_pad = 0x00; break;
  }
}
