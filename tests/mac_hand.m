// A hand inside the Mac window, for tests/mac.py: it types, clicks and looks without permissions or the real keyboard.
// Loaded with DYLD_INSERT_LIBRARIES. Commands come from the file CURLEW_HAND names, one per line; answers go to stdout.
#include <dlfcn.h>
#import <AppKit/AppKit.h>
#import <IOSurface/IOSurfaceObjC.h>
#import <objc/runtime.h>

/// As much of a drag as Curlew looks at.
@interface Drop : NSObject
@property NSPasteboard *draggingPasteboard;
@end
@implementation Drop
@end

/// A click of the middle button, as much of it as Curlew looks at.
@interface Middle : NSObject
@property NSPoint locationInWindow;
@property NSEventType type;
@property NSInteger buttonNumber;
@property NSEventModifierFlags modifierFlags;
@end
@implementation Middle
@end

static int strays;  // Real keys and clicks that were kept out

static NSWindow *window(void) {
    for (NSWindow *w in NSApp.windows) if ([w.contentView respondsToSelector:NSSelectorFromString(@"tellSize")]) return w;
    return nil;
}

static void press(int code, NSString *text, NSString *plain, NSEventModifierFlags flags) {
    NSWindow *w = window();
    NSEvent *e = [NSEvent keyEventWithType:NSEventTypeKeyDown location:NSZeroPoint modifierFlags:flags timestamp:0 windowNumber:w.windowNumber context:nil characters:text charactersIgnoringModifiers:plain isARepeat:NO keyCode:(unsigned short)code];
    if ((flags & NSEventModifierFlagCommand) && [NSApp.mainMenu performKeyEquivalent:e]) return;
    [w.contentView keyDown:e];
}

static void mouse(NSEventType type, double x, double y, SEL action) {
    NSWindow *w = window();
    NSEvent *e = [NSEvent mouseEventWithType:type location:[w.contentView convertPoint:NSMakePoint(x, y) toView:nil] modifierFlags:0 timestamp:0 windowNumber:w.windowNumber context:nil eventNumber:0 clickCount:1 pressure:1];
    // The view that AppKit would choose, also in the title bar
    NSView *v = [w.contentView.superview hitTest:[w.contentView.superview convertPoint:e.locationInWindow fromView:nil]];
    if (action == @selector(mouseDown:)) [v mouseDown:e]; else if (action == @selector(mouseDragged:)) [v mouseDragged:e]; else if (action == @selector(otherMouseDown:)) [v otherMouseDown:e]; else [v mouseUp:e];
}

static NSString *obey(NSArray<NSString *> *a) {
    NSString *what = a[0];
    if ([what isEqual:@"key"]) {
        NSString *mods = a.count > 3 ? a[3] : @"";
        NSEventModifierFlags f = ([mods containsString:@"cmd"] ? NSEventModifierFlagCommand : 0) | ([mods containsString:@"shift"] ? NSEventModifierFlagShift : 0) | ([mods containsString:@"alt"] ? NSEventModifierFlagOption : 0);
        // Shift makes a capital, as on a keyboard
        NSString *c = f & NSEventModifierFlagShift ? a[2].uppercaseString : a[2];
        press(a[1].intValue, c, c, f);
    } else if ([what isEqual:@"type"]) {
        [(id)window().contentView insertText:a[1] replacementRange:NSMakeRange(NSNotFound, 0)];
    } else if ([what isEqual:@"click"]) {
        mouse(NSEventTypeLeftMouseDown, a[1].doubleValue, a[2].doubleValue, @selector(mouseDown:));
        mouse(NSEventTypeLeftMouseUp, a[1].doubleValue, a[2].doubleValue, @selector(mouseUp:));
    } else if ([what isEqual:@"drag"]) {
        double from = a[1].doubleValue, to = a[3].doubleValue;
        mouse(NSEventTypeLeftMouseDown, from, a[2].doubleValue, @selector(mouseDown:));
        for (int i = 1; i <= 20; i++) mouse(NSEventTypeLeftMouseDragged, from + (to - from) * i / 20, a[2].doubleValue, @selector(mouseDragged:));
        mouse(NSEventTypeLeftMouseUp, to, a[2].doubleValue, @selector(mouseUp:));
    } else if ([what isEqual:@"middle"]) {
        NSWindow *w = window();
        Middle *e = [Middle new];
        e.type = NSEventTypeOtherMouseDown;
        e.buttonNumber = 2;
        e.locationInWindow = [w.contentView convertPoint:NSMakePoint(a[1].doubleValue, a[2].doubleValue) toView:nil];
        [w.contentView otherMouseDown:(id)e];
    } else if ([what isEqual:@"shot"]) {
        // The whole window with its title bar, as plain pixels. The new headers hide this function; for our own window it needs no permission
        CGImageRef (*take)(CGRect, uint32_t, uint32_t, uint32_t) = dlsym(RTLD_DEFAULT, "CGWindowListCreateImage");
        CGImageRef image = take(CGRectNull, 1 << 3, (uint32_t)window().windowNumber, 1 << 0);
        if (!image) return @"none";
        double k = a[2].doubleValue;
        size_t w = (size_t)(window().frame.size.width * k), h = (size_t)(window().frame.size.height * k);
        NSMutableData *px = [NSMutableData dataWithLength:w * h * 4];
        CGColorSpaceRef colours = CGColorSpaceCreateWithName(kCGColorSpaceSRGB);
        CGContextRef c = CGBitmapContextCreate(px.mutableBytes, w, h, 8, w * 4, colours, kCGImageAlphaPremultipliedFirst | kCGBitmapByteOrder32Little);
        CGContextSetInterpolationQuality(c, kCGInterpolationHigh);
        CGContextDrawImage(c, CGRectMake(0, 0, w, h), image);
        [px writeToFile:a[1] atomically:YES];
        CGContextRelease(c);
        CGColorSpaceRelease(colours);
        CGImageRelease(image);
        return [NSString stringWithFormat:@"%zu %zu", w, h];
    } else if ([what isEqual:@"save"]) {
        IOSurface *s = window().contentView.layer.contents;
        [s lockWithOptions:kIOSurfaceLockReadOnly seed:nil];
        unsigned char *rows = s.baseAddress;
        CGColorSpaceRef colours = CGColorSpaceCreateDeviceRGB();
        CGContextRef c = CGBitmapContextCreate(rows, s.width, s.height, 8, s.bytesPerRow, colours, kCGImageAlphaNoneSkipFirst | kCGBitmapByteOrder32Little);
        CGImageRef image = CGBitmapContextCreateImage(c);
        [[[[NSBitmapImageRep alloc] initWithCGImage:image] representationUsingType:NSBitmapImageFileTypePNG properties:@{}] writeToFile:a[1] atomically:YES];
        CGImageRelease(image);
        CGContextRelease(c);
        CGColorSpaceRelease(colours);
        [s unlockWithOptions:kIOSurfaceLockReadOnly seed:nil];
    } else if ([what isEqual:@"size"]) {
        [window() setContentSize:NSMakeSize(a[1].doubleValue, a[2].doubleValue)];
    } else if ([what isEqual:@"close"]) {
        [window() performClose:nil];
    } else if ([what isEqual:@"quit"]) {
        [NSApp performSelector:@selector(terminate:) withObject:nil afterDelay:0];  // It waits in a loop of its own
    } else if ([what isEqual:@"strays"]) {
        return @(strays).stringValue;
    } else if ([what isEqual:@"title"]) {
        return window().title;
    } else if ([what isEqual:@"drop"]) {
        Drop *d = [Drop new];
        d.draggingPasteboard = [NSPasteboard pasteboardWithUniqueName];
        [d.draggingPasteboard writeObjects:@[[NSURL fileURLWithPath:a[1]]]];
        [(id)window().contentView performDragOperation:(id)d];
    } else if ([what isEqual:@"sheet"]) {
        NSWindow *s = window().attachedSheet;
        NSString *name = s ? NSStringFromClass(s.class) : @"none";
        if (s && a.count > 1) [window() endSheet:s returnCode:NSModalResponseCancel];
        return name;
    } else if ([what isEqual:@"pixel"]) {
        IOSurface *s = window().contentView.layer.contents;
        double k = window().contentView.layer.contentsScale;
        size_t x = (size_t)(a[1].doubleValue * k), y = (size_t)(a[2].doubleValue * k);
        if (!s || x >= (size_t)s.width || y >= (size_t)s.height) return @"none";
        [s lockWithOptions:kIOSurfaceLockReadOnly seed:nil];
        uint32_t p = *(uint32_t *)((char *)s.baseAddress + y * s.bytesPerRow + x * 4);
        [s unlockWithOptions:kIOSurfaceLockReadOnly seed:nil];
        return [NSString stringWithFormat:@"%08x %ldx%ld", p, (long)(s.width / k), (long)(s.height / k)];
    }
    return @"ok";
}

// The window doesn't come to the front, and what the person at this Mac types and clicks isn't for it
static void stay(id app, SEL what, BOOL others) {}

__attribute__((constructor)) static void start(void) {
    const char *path = getenv("CURLEW_HAND");
    if (!path) return;
    method_setImplementation(class_getInstanceMethod(NSApplication.class, @selector(activateIgnoringOtherApps:)), (IMP)stay);
    NSEventMask real = NSEventMaskKeyDown | NSEventMaskKeyUp | NSEventMaskLeftMouseDown | NSEventMaskLeftMouseUp | NSEventMaskRightMouseDown | NSEventMaskLeftMouseDragged | NSEventMaskMouseMoved | NSEventMaskScrollWheel;
    [NSEvent addLocalMonitorForEventsMatchingMask:real handler:^NSEvent *(NSEvent *e) { strays++; return nil; }];
    [NSThread detachNewThreadWithBlock:^{
        // Not stdio: it would hold a lock that leaving the program waits for
        int f = open(path, O_RDONLY);
        NSMutableData *line = [NSMutableData new];
        for (char c; read(f, &c, 1) == 1;) {
            if (c != '\n') {
                [line appendBytes:&c length:1];
                continue;
            }
            NSString *text = [[NSString alloc] initWithData:line encoding:NSUTF8StringEncoding];
            line.length = 0;
            __block NSString *out;
            dispatch_sync(dispatch_get_main_queue(), ^{ out = obey([text componentsSeparatedByString:@"\t"]); });
            printf("%s\n", out.UTF8String);
            fflush(stdout);
        }
    }];
}
