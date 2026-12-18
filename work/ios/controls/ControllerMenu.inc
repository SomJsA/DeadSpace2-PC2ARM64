-(void)controllerMenu:(UILongPressGestureRecognizer *)g{
    if(g.state!=UIGestureRecognizerStateBegan||!_active||!_playing||!_pad.hidden||self.presentedViewController)return;
    // Freeze the guest while deciding. The app has one native session per process.
    _controllerMenu=YES;
    [_hardware suspend];[_pad reset];ios_running(0);ios_audio_foreground(NO);
    __weak DS2Launcher *weakSelf=self;
    UIAlertController *sheet=[UIAlertController alertControllerWithTitle:@"手柄操作"
        message:@"结束会丢失未保存的进度。返回启动器后可以改设置，再次启动游戏需要重新打开应用。"
        preferredStyle:UIAlertControllerStyleAlert];
    [sheet addAction:[UIAlertAction actionWithTitle:@"继续游戏" style:UIAlertActionStyleCancel handler:^(UIAlertAction *a){
        [weakSelf resumeController:NO];
    }]];
    [sheet addAction:[UIAlertAction actionWithTitle:@"本局改用触屏" style:UIAlertActionStyleDefault handler:^(UIAlertAction *a){
        [weakSelf resumeController:YES];
    }]];
    [sheet addAction:[UIAlertAction actionWithTitle:@"结束并返回启动器" style:UIAlertActionStyleDestructive handler:^(UIAlertAction *a){
        [weakSelf didFinish:0];
    }]];
    [self presentViewController:sheet animated:YES completion:nil];
}
-(void)resumeController:(BOOL)touch{
    if(!_playing)return;
    _controllerMenu=NO;
    if(touch){[_hardware end];_hardware=nil;_pad.hidden=NO;[_pad setNeedsLayout];}
    if(_active){[_hardware resume];ios_audio_foreground(YES);ios_running(1);}
}
