#import <Foundation/Foundation.h>
#define main readchannels
#include "sensors.c"
#undef main
int main(void){
 @autoreleasepool {
 printf("thermal,%ld\n",(long)[[NSProcessInfo processInfo] thermalState]);
 return readchannels();
 }
}
