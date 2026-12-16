#import <UIKit/UIKit.h>
#import "ios_data.h"
#import "r34_schema.h"
extern int r34_apply(const int *,int);
extern int r34_start(int,int);
extern int r34_get(int);
void DS2OpenPreferences(UIViewController *owner,NSInteger page,void (^close)(void));
NSString *DS2Summary(void);
BOOL DS2Prepare(DS2Packs *packs);