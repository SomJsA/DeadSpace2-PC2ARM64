#pragma once
#import <UIKit/UIKit.h>

NSDictionary *DS2ReadTouchProfile(BOOL dv);
NSDictionary *DS2ReadTouchSensitivity(void);
void DS2OpenTouchEditor(UIViewController *owner, BOOL dv);
NSString *DS2TouchActionName(NSInteger value);
