/* Test copy only: the emulated screen lacks the alpha picture format the Pi supports. */
#define _GNU_SOURCE
#include <stdarg.h>
#include <stdint.h>
#include <unistd.h>
#include <sys/syscall.h>
int ioctl(int fd,unsigned long r,...){va_list a;va_start(a,r);void*p=va_arg(a,void*);va_end(a);
 unsigned n=r&0xff,t=(r>>8)&0xff; uint32_t*u=p; if(t==0x64&&n==0xB8&&u[3]==0x34325241)u[3]=0x34325258; if(t==0x64&&n==0xAE&&u[5]==32)u[5]=24;
 return syscall(SYS_ioctl,fd,r,p);}
