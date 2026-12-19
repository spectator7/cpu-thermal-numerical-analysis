#include <CoreFoundation/CoreFoundation.h>
#include <stdio.h>
extern void *IOHIDEventSystemClientCreate(CFAllocatorRef);
extern CFArrayRef IOHIDEventSystemClientCopyServices(void*);
extern CFStringRef IOHIDServiceClientCopyProperty(void*,CFStringRef);
extern void *IOHIDServiceClientCopyEvent(void*,int,int,int);
extern double IOHIDEventGetFloatValue(void*,int);
int main(){
 void *client=IOHIDEventSystemClientCreate(NULL);
 if(!client)return 1;
 CFArrayRef list=IOHIDEventSystemClientCopyServices(client);
 if(!list)return 2;
 for(int i=0;i<CFArrayGetCount(list);i++){
 void *svc=(void*)CFArrayGetValueAtIndex(list,i);
 void *e=IOHIDServiceClientCopyEvent(svc,15,0,0);
 if(!e)continue;
 CFStringRef n=IOHIDServiceClientCopyProperty(svc,CFSTR("Product"));
 char buf[256];
 if(n && CFStringGetCString(n,buf,256,kCFStringEncodingUTF8))
 printf("%s,%.3f\n",buf,IOHIDEventGetFloatValue(e,15<<16));
 }
 return 0;
}
