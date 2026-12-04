#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <setjmp.h>
#include <signal.h>
#include <unistd.h>
/* engine_main.c -- CV2 pilot engine driver (banks 0+1+3+4+7).
   Appended INSIDE the combined TU (sees runtime.h globals). */
static void b7_entry_C000(void);
static void b7_entry_C046(void);
static void sigdie(int s) {
    char b[128]; int n = 0;
    const char *m = "DIED sig=";
    while (*m) b[n++] = *m++;
    b[n++] = '0' + (s/10)%10; b[n++] = '0' + s%10; b[n++] = '\n';
    (void)write(2, b, (unsigned)n);
    _exit(42);
}
extern uint64_t cycles; extern uint16_t nmi_pc;
extern uint64_t wall_no;
static void sigalrm(int s) {
    (void)s;
    char b[160]; int n = 0, i;
    unsigned long long v[3];
    v[0]=nmi_pc; v[1]=wall_no; v[2]=cycles;
    const char *m = "WATCH pc=";
    while (*m) b[n++] = *m++;
    for (i = 0; i < 3; i++) {
        int d = 0; unsigned long long t = v[i]; char tmp[24]; int k = 0;
        if (t == 0) tmp[k++] = '0';
        while (t > 0) { tmp[k++] = '0' + (t % 10); t /= 10; }
        while (k > 0) b[n++] = tmp[--k];
        b[n++] = i < 2 ? ' ' : 10; /* newline */
    }
    (void)write(2, b, (unsigned)n);
    alarm(10);
}
static void sigsetup(void) {
    signal(11, sigdie); signal(4, sigdie); signal(7, sigdie); signal(6, sigdie);
    signal(14, sigalrm); alarm(10);
}
static jmp_buf eng_jb;
static const char *trap_site;
static int trap_count;
static int target_frames;
static FILE *snapf;
static void engine_trap(const char *site) {
    if (++trap_count > 12) { printf("TRAP-STORM stop at %s\n", site); exit(3); }
    printf("TRAP %s (nmi_pc=%04X wall=%llu)\n", site, (unsigned)nmi_pc, (unsigned long long)wall_no);
    longjmp(eng_jb, 1);
}
static uint8_t tape_pad[65536];
static void load_tape(const char *path) {
    FILE *f = fopen(path, "r");
    if (!f) { printf("no tape %s\n", path); exit(2); }
    int fr; unsigned mk;
    int lastf = 0; uint8_t lastm = 0;
    while (fscanf(f, "%d %x", &fr, &mk) == 2) {
        for (int i = lastf; i < fr && i < 65536; i++) tape_pad[i] = lastm;
        lastm = (uint8_t)mk; lastf = fr;
    }
    for (int i = lastf; i < 65536; i++) tape_pad[i] = lastm;
    fclose(f);
}
static uint8_t pad_sample(uint64_t wall) {
    return wall < 65536 ? tape_pad[wall] : 0;
}
static void dump_snap(int fr) {
    fwrite(ram, 1, 0x800, snapf); fwrite(vram, 1, 0x800, snapf);
    uint8_t ftr[64]; int i;
    for (i = 0; i < 32; i++) ftr[i] = pal[i];
    ftr[32]=scx; ftr[33]=scy; ftr[34]=reg2000; ftr[35]=chr0; ftr[36]=chr1; ftr[37]=mmc_ctrl;
    for (i = 38; i < 64; i++) ftr[i] = 0;
    ftr[38]=(uint8_t)(nmi_pc&0xFF); ftr[39]=(uint8_t)(nmi_pc>>8);
    ftr[40]=A; ftr[41]=X; ftr[42]=Y; ftr[43]=S; ftr[44]=P;
    ftr[45]=(uint8_t)((swbank-prg[0])>>14); ftr[46]=(uint8_t)(fr&0xFF); ftr[47]=(uint8_t)((fr>>8)&0xFF);
    fwrite(ftr, 1, 64, snapf);
}
static int nmi_seen;
static void nmi_hook(const char *site, uint64_t frame) {
    (void)site;
    nmi_seen++;
    if ((nmi_seen % 30) == 0) dump_snap((int)frame);
    if (nmi_seen >= target_frames) longjmp(eng_jb, 2);
}
int main(int argc, char **argv) {
    setvbuf(stdout, ((void*)0), _IONBF, 0);
    sigsetup();
    const char *romp = argc>1?argv[1]:"ROM";
    const char *tapep = argc>2?argv[2]:"TAPE";
    target_frames = argc>3?atoi(argv[3]):600;
    FILE *rf = fopen(romp,"rb");
    if (!rf) { printf("no rom\n"); return 2; }
    uint8_t hdr[16];
    if (fread(hdr,1,16,rf)!=16||memcmp(hdr,"NES\032",4)!=0){printf("bad rom\n");return 2;}
    for (int i=0;i<8;i++) if(fread(prg[i],1,0x4000,rf)!=0x4000){printf("short rom\n");return 2;}
    fclose(rf);
    load_tape(tapep);
    A=0;X=0;Y=0;S=0xFD;P=0x24;cycles=0;wall_no=0;ppu_frame=1;
    swbank=prg[0]; synced_cyc=0; mcpu_clk=0; ppu_mclk=0; mmc_shift=0; mmc_count=0; mmc_ctrl=0x0C;
    reg2000=0; pad_pos1=8; pad_pos2=8; strobe=0;
    nmi_armed=1; pad_sample_fn=pad_sample; nmi_fire_fn=b7_entry_C046;
    nmi_log_fn=nmi_hook;
    snapf = fopen("eng_snap.bin","wb");
    int rc = setjmp(eng_jb);
    if (rc == 0) {
        printf("reset: calling b7_entry_C000\n");
        b7_entry_C000();
        printf("reset returned?! wall=%llu\n",(unsigned long long)wall_no);
    } else if (rc == 1) {
        printf("TRAP-DURING-RUN wall=%llu nmis=%d\n",(unsigned long long)wall_no,nmi_seen);
    } else {
        printf("target frames reached: nmis=%d wall=%llu traps=%d\n",nmi_seen,(unsigned long long)wall_no,trap_count);
    }
    fclose(snapf);
    return rc == 2 ? 0 : 3;
}
