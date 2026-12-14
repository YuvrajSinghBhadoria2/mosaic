#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <mach/mach.h>
#include <sys/resource.h>
static long resident_kb() { struct task_basic_info ti; mach_msg_type_number_t n = TASK_BASIC_INFO_COUNT; if (task_info(mach_task_self(), TASK_BASIC_INFO, (task_info_t)&ti, &n) != KERN_SUCCESS) return -1; return (long)(ti.resident_size/1024); }
int main() {
    const size_t MB = 1024*1024, N = 200*MB;
    char *p = (char*)mmap(NULL, N, PROT_READ|PROT_WRITE, MAP_PRIVATE|MAP_ANONYMOUS, -1, 0);
    if (p == MAP_FAILED) { perror("mmap"); return 1; }
    memset(p, 0xCD, N);
    printf("touched: resident=%ldKB\n", resident_kb());
    if (munmap(p, 120*MB) != 0) { perror("munmap"); return 1; }
    printf("munmap 120MB head: resident=%ldKB\n", resident_kb());
    char *q = mmap(p, 120*MB, PROT_READ|PROT_WRITE, MAP_PRIVATE|MAP_ANONYMOUS|MAP_FIXED, -1, 0);
    if (q == MAP_FAILED) { perror("remap"); return 1; }
    p[10] = 42;
    printf("remapped+write1byte: resident=%ldKB byte=%d\n", resident_kb(), (int)p[10]);
    munmap(p, N); peak: ;
    getrusage(0, &(struct rusage){0});
    printf("done\n");
    return 0;
}
