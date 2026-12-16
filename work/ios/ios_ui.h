#pragma once
#import <UIKit/UIKit.h>
#import <QuartzCore/QuartzCore.h>
#import "ios_host.h"

void ios_audio_foreground(BOOL);
void ios_audio_start(void);
void ios_audio_metrics(void);
void ios_audio_end(void);
void ios_audio_manual_resume(void);
void ios_set_layer(CAEAGLLayer *);
void ios_first_frame(void);
@interface DS2Surface : UIView
@end
@interface DS2Pad : UIView
@property(nonatomic) BOOL invert;
-(void)reset;
@end
