#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <mach/mach.h>
#include <unistd.h>
static long resident_kb() {
    struct task_basic_info ti;
    mach_msg_type_number_t n = TASK_BASIC_INFO_COUNT;
    if (task_info(mach_task_self(), TASK_BASIC_INFO, (task_info_t)&ti, &n) != KERN_SUCCESS) return -1;
    return (long)(ti.resident_size / 1024);
}
static long footprint_kb() {
    struct task_vm_info ti;
    mach_msg_type_number_t n = TASK_VM_INFO_COUNT;
    if (task_info(mach_task_self(), TASK_VM_INFO, (task_info_t)&ti, &n) != KERN_SUCCESS) return -1;
    return (long)(ti.phys_footprint / 1024);
}
int main() {
    const size_t MB = 1024*1024, N = 200*MB;
    char *p = (char*)malloc(N);
    if (!p) { perror("malloc"); return 1; }
    memset(p, 0xAB, N);  // touch all pages
    printf("after touch:    resident=%ldKB footprint=%ldKB\n", resident_kb(), footprint_kb());
    int rc = madvise(p, N, MADV_FREE);
    printf("madvise(FREE) rc=%d resident=%ldKB footprint=%ldKB\n", rc, resident_kb(), footprint_kb());
    // touch again (pages may be purged -> becomes zeros; either way readable)
    volatile char s = p[12345];
    printf("after re-read:  resident=%ldKB footprint=%ldKB byte=%d\n", resident_kb(), footprint_kb(), (int)s);
    free(p);
    printf("after free:     resident=%ldKB footprint=%ldKB\n", resident_kb(), footprint_kb());
    return 0;
}
