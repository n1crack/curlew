// The Mac's side of the window: AppKit on the main thread, and nothing Curlew decides.
//
// It shows the pixels Curlew draws and passes on keys, clicks and the clipboard. Both sides talk over a socket pair,
// so Curlew's loop is the same one it uses with X11. A message is two u32, kind and length, then that many bytes.
// The other end is src/window/mac.blood.
#import <AppKit/AppKit.h>
#import <CoreServices/CoreServices.h>
#import <IOSurface/IOSurfaceObjC.h>
#import <QuartzCore/QuartzCore.h>
#include <errno.h>
#include <fcntl.h>
#include <malloc/malloc.h>
#include <mach/vm_statistics.h>
#include <sys/mman.h>
#include <sys/socket.h>
#include <unistd.h>

enum { HELLO, SIZE, KEY, PRESS, RELEASE, MOVE, LEAVE, FOCUS, PASTED, CLOSE, WHEEL, PICKED, FILE_AT, LOOK = 15 };  // To Curlew
enum { OPEN, DRAW, TITLE, COPY, PASTE, CURSOR, MENU, ASK_FILE, TABS, REST };                                 // From Curlew
enum { SHIFT = 1, CTRL = 2, ALT = 4 };
enum { TEXT, ENTER, TAB, ESCAPE, BACK, DELETE, LEFT, RIGHT, UP, DOWN, HOME, END, PAGE_UP, PAGE_DOWN, FUNCTION = 100 };

static int wire = -1;

// What Curlew said and nobody did yet: kind and data, in pairs
static NSMutableArray *heard;
static NSCondition *arrived;
static void hear(void);

static void put(const void *data, size_t n) {
    for (const char *p = data; n > 0;) {
        ssize_t done = write(wire, p, n);
        if (done < 0 && errno == EINTR) continue;
        if (done <= 0) return;  // Curlew has gone; the reader notices too
        p += done;
        n -= (size_t)done;
    }
}

static BOOL get(void *to, size_t n) {
    for (char *p = to; n > 0;) {
        ssize_t got = read(wire, p, n);
        if (got < 0 && errno == EINTR) continue;
        if (got <= 0) return NO;
        p += got;
        n -= (size_t)got;
    }
    return YES;
}

static void tell(uint32_t kind, const int32_t *numbers, uint32_t count, NSString *text) {
    NSData *bytes = [text dataUsingEncoding:NSUTF8StringEncoding];
    uint32_t head[2] = {kind, count * 4 + (uint32_t)bytes.length};
    NSMutableData *all = [NSMutableData dataWithBytes:head length:8];
    if (count) [all appendBytes:numbers length:count * 4];
    if (bytes) [all appendData:bytes];
    put(all.bytes, all.length);
}

/// Whether the Mac is dark or light. The window's own appearance follows its picture, so that doesn't say it.
static void tell_look(void) {
    NSString *style = [NSUserDefaults.standardUserDefaults stringForKey:@"AppleInterfaceStyle"];
    tell(LOOK, (int32_t[]){[style isEqualToString:@"Dark"]}, 1, nil);
}

static void key(int code, int mods, NSString *text) { tell(KEY, (int32_t[]){mods, code}, 2, text); }

// ---------------------------------------------------------------- the picture

@interface CurlewView : NSView <NSTextInputClient>
@end

@implementation CurlewView {
    // The screen shows one while the reader writes the other. `missed` is what the hidden one hasn't got yet, `fresh` says
    // that it waits to be shown. While nothing happens there's only one. Each picture is big, so there are no other copies
    IOSurface *shown, *hidden;
    NSRect missed;
    BOOL fresh, writing;
    uint32_t colour;
    NSUInteger drawn;
    double wheel;
    NSString *marked;
    NSCursor *cursor;
@public
    int tabs[4];  // From where to where the title bar has tabs, and the environment
}

- (BOOL)isFlipped { return YES; }
- (BOOL)acceptsFirstResponder { return YES; }
- (BOOL)acceptsFirstMouse:(NSEvent *)event { return YES; }

- (int)scale { return self.window.backingScaleFactor >= 1.5 ? 2 : 1; }

- (void)tellSize {
    if (!self.window) return;
    NSSize s = self.bounds.size;
    int k = self.scale;
    tell(SIZE, (int32_t[]){(int)s.width * k, (int)s.height * k, k}, 3, nil);
}

/// While AppKit animates or drags the window's edge it leaves no time for the main queue, so the picture for each step
/// is waited for here. One that takes too long comes later, as always.
- (void)setFrameSize:(NSSize)size {
    [super setFrameSize:size];
    [self tellSize];
    if (!shown || !self.window) return;
    long w = (long)size.width * self.scale, h = (long)size.height * self.scale;
    NSDate *limit = [NSDate dateWithTimeIntervalSinceNow:0.04];
    while (shown.width != w || shown.height != h) {
        [arrived lock];
        while (!heard.count && [arrived waitUntilDate:limit]) {}
        BOOL any = heard.count > 0;
        [arrived unlock];
        if (!any) return;
        hear();
    }
}

- (void)viewDidChangeBackingProperties {
    [super viewDidChangeBackingProperties];
    [self tellSize];
}

- (void)updateTrackingAreas {
    [super updateTrackingAreas];
    for (NSTrackingArea *a in self.trackingAreas) [self removeTrackingArea:a];
    NSTrackingAreaOptions what = NSTrackingMouseMoved | NSTrackingMouseEnteredAndExited | NSTrackingActiveInKeyWindow | NSTrackingInVisibleRect;
    [self addTrackingArea:[[NSTrackingArea alloc] initWithRect:NSZeroRect options:what owner:self userInfo:nil]];
}

static IOSurface *surface(int w, int h) {
    IOSurface *s = [[IOSurface alloc] initWithProperties:@{IOSurfacePropertyKeyWidth: @(w), IOSurfacePropertyKeyHeight: @(h), IOSurfacePropertyKeyBytesPerElement: @4, IOSurfacePropertyKeyPixelFormat: @(kCVPixelFormatType_32BGRA)}];
    CGColorSpaceRef colours = CGColorSpaceCreateWithName(kCGColorSpaceSRGB);
    CFPropertyListRef list = CGColorSpaceCopyPropertyList(colours);
    IOSurfaceSetValue((__bridge IOSurfaceRef)s, kIOSurfaceColorSpace, list);
    CFRelease(list);
    CGColorSpaceRelease(colours);
    return s;
}

/// A part of the picture, straight from the wire: x, y, w, h, then the size of the whole, then rows of blue, green, red and
/// an unused byte. This is the reader's thread; `turn` shows it. When it wasn't shown yet, the next part goes on top.
- (BOOL)take:(uint32_t)length {
    int32_t n[6];
    if (length < sizeof n || !get(n, sizeof n)) return NO;
    int x = n[0], y = n[1], w = n[2], h = n[3];
    if (x < 0 || y < 0 || w <= 0 || h <= 0 || n[4] > 16384 || n[5] > 16384 || x + w > n[4] || y + h > n[5] || length != sizeof n + (size_t)w * h * 4) return NO;
    IOSurface *to, *from;
    NSRect old = NSZeroRect, part = NSMakeRect(x, y, w, h);
    @synchronized (self) {
        from = shown;
        BOOL fits = hidden && hidden.width == n[4] && hidden.height == n[5];
        if (!fits) hidden = surface(n[4], n[5]);
        if (!hidden) return NO;
        if (fits && fresh) missed = NSUnionRect(missed, part);
        else {
            // A new one has nothing of the picture yet
            if (from.width == n[4] && from.height == n[5]) old = fits ? missed : NSMakeRect(0, 0, n[4], n[5]);
            missed = part;
        }
        fresh = NO;
        writing = YES;
        to = hidden;
    }
    [to lockWithOptions:0 seed:nil];
    if (!NSIsEmptyRect(old) && !NSContainsRect(part, old)) {
        [from lockWithOptions:kIOSurfaceLockReadOnly seed:nil];
        for (size_t i = old.origin.y; i < NSMaxY(old); i++)
            memcpy((char *)to.baseAddress + i * to.bytesPerRow + (size_t)old.origin.x * 4, (const char *)from.baseAddress + i * from.bytesPerRow + (size_t)old.origin.x * 4, (size_t)old.size.width * 4);
        [from unlockWithOptions:kIOSurfaceLockReadOnly seed:nil];
    }
    BOOL whole = YES;
    for (int i = 0; i < h && whole; i++) {
        uint32_t *row = (uint32_t *)((char *)to.baseAddress + (size_t)(y + i) * to.bytesPerRow) + x;
        whole = get(row, (size_t)w * 4);
        // The fourth byte says that they aren't see-through
        for (int j = 0; j < w; j++) row[j] |= 0xff000000;
    }
    uint32_t corner = *(uint32_t *)to.baseAddress;
    [to unlockWithOptions:0 seed:nil];
    @synchronized (self) {
        fresh = YES;
        writing = NO;
        colour = corner;
    }
    return whole;
}

/// Shows what was written, on the main thread.
- (void)turn {
    @synchronized (self) {
        if (!fresh) return;
        fresh = NO;
        IOSurface *next = hidden;
        hidden = shown;
        shown = next;
    }
    [self dress:(const uint8_t *)&colour];
    [CATransaction begin];
    CATransaction.disableActions = YES;
    self.layer.contentsScale = self.scale;
    self.layer.contents = shown;
    [CATransaction commit];
    NSUInteger now = ++drawn;
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW, NSEC_PER_SEC), dispatch_get_main_queue(), ^{ if (now == self->drawn) [self rest]; });
}

/// Nothing was drawn for a second, so the second picture and what malloc kept can go.
- (void)rest {
    @synchronized (self) { if (!fresh && !writing) hidden = nil; }
    malloc_zone_pressure_relief(NULL, 0);
}

/// The title bar takes the colour of the window's top left corner, and light or dark with it.
- (void)dress:(const uint8_t *)p {
    NSColor *c = [NSColor colorWithSRGBRed:p[2] / 255.0 green:p[1] / 255.0 blue:p[0] / 255.0 alpha:1];
    if ([c isEqual:self.window.backgroundColor]) return;
    self.window.backgroundColor = c;
    BOOL dark = p[1] < 128;
    self.window.appearance = [NSAppearance appearanceNamed:dark ? NSAppearanceNameDarkAqua : NSAppearanceNameAqua];
}

// ---------------------------------------------------------------- the mouse

- (void)point:(int)look {
    cursor = look == 1 ? NSCursor.IBeamCursor : look == 2 ? NSCursor.pointingHandCursor : look == 3 ? NSCursor.resizeLeftRightCursor : look == 4 ? NSCursor.resizeUpDownCursor : NSCursor.arrowCursor;
    [self.window invalidateCursorRectsForView:self];
    [cursor set];
}

- (void)resetCursorRects { [self addCursorRect:self.bounds cursor:cursor ?: NSCursor.arrowCursor]; }

- (void)menu:(NSString *)rows {
    NSMenu *m = [NSMenu new];
    m.autoenablesItems = NO;
    NSArray *titles = [rows componentsSeparatedByString:@"\n"];
    for (NSUInteger i = 0; i < titles.count; i++) {
        if (![titles[i] length]) {
            [m addItem:NSMenuItem.separatorItem];
            continue;
        }
        NSArray<NSString *> *parts = [titles[i] componentsSeparatedByString:@"\t"];
        NSArray<NSString *> *keys = [parts.count > 1 ? parts[1] : @"" componentsSeparatedByString:@" "];
        NSString *last = keys.lastObject.lowercaseString;
        if ([last hasPrefix:@"f"] && last.length > 1) last = [NSString stringWithFormat:@"%C", (unichar)(NSF1FunctionKey + [last substringFromIndex:1].intValue - 1)];
        // "Copy Request ▸ Address" is the row Address of the menu Copy Request
        NSArray<NSString *> *path = [parts[0] componentsSeparatedByString:@" ▸ "];
        NSMenu *into = m;
        if (path.count > 1) {
            NSMenuItem *holder = m.itemArray.lastObject;
            if (!holder.submenu || ![holder.title isEqualToString:path[0]]) {
                holder = [m addItemWithTitle:path[0] action:nil keyEquivalent:@""];
                holder.submenu = [[NSMenu alloc] initWithTitle:path[0]];
                holder.submenu.autoenablesItems = NO;
            }
            into = holder.submenu;
        }
        NSMenuItem *item = [into addItemWithTitle:path.lastObject action:@selector(pick:) keyEquivalent:[keys containsObject:@"Shift"] ? last.uppercaseString : last];
        item.keyEquivalentModifierMask = ([keys containsObject:@"Cmd"] ? NSEventModifierFlagCommand : 0) | ([keys containsObject:@"Shift"] ? NSEventModifierFlagShift : 0) | ([keys containsObject:@"Alt"] ? NSEventModifierFlagOption : 0);
        item.target = self;
        item.tag = (NSInteger)i;
    }
    [m popUpMenuPositioningItem:nil atLocation:[self convertPoint:self.window.mouseLocationOutsideOfEventStream fromView:nil] inView:self];
}

- (void)pick:(NSMenuItem *)item { tell(PICKED, (int32_t[]){(int)item.tag}, 1, nil); }

static int mods_of(NSEvent *e) {
    NSEventModifierFlags f = e.modifierFlags;
    return (f & NSEventModifierFlagShift ? SHIFT : 0) | (f & (NSEventModifierFlagCommand | NSEventModifierFlagControl) ? CTRL : 0) | (f & NSEventModifierFlagOption ? ALT : 0);
}

- (void)mouse:(NSEvent *)e as:(uint32_t)kind {
    NSPoint p = [self convertPoint:e.locationInWindow fromView:nil];
    int k = self.scale;
    // Control and a click is the other right button
    int button = e.type == NSEventTypeOtherMouseDown ? 2 : e.type == NSEventTypeLeftMouseDown && !(e.modifierFlags & NSEventModifierFlagControl) ? 1 : 3;
    tell(kind, (int32_t[]){(int)floor(p.x * k), (int)floor(p.y * k), button, mods_of(e)}, 4, nil);
}

// The title bar is ours, but beside the tabs it does what every title bar does
- (BOOL)mouseDownCanMoveWindow { return NO; }
- (void)mouseDown:(NSEvent *)e {
    NSPoint p = [self convertPoint:e.locationInWindow fromView:nil];
    double x = p.x * self.scale, bar = self.bounds.size.height - self.window.contentLayoutRect.size.height;
    if (p.y >= bar || (x >= tabs[0] && x < tabs[1]) || (x >= tabs[2] && x < tabs[3])) return [self mouse:e as:PRESS];
    if (e.clickCount == 2) return [[NSUserDefaults.standardUserDefaults stringForKey:@"AppleActionOnDoubleClick"] isEqual:@"Minimize"] ? [self.window miniaturize:nil] : [self.window zoom:nil];
    [self.window performWindowDragWithEvent:e];
}
- (void)otherMouseDown:(NSEvent *)e { if (e.buttonNumber == 2) [self mouse:e as:PRESS]; }
- (void)rightMouseDown:(NSEvent *)e { [self mouse:e as:PRESS]; }
- (void)mouseUp:(NSEvent *)e { [self mouse:e as:RELEASE]; }
- (void)mouseMoved:(NSEvent *)e { [self mouse:e as:MOVE]; }
- (void)mouseDragged:(NSEvent *)e { [self mouse:e as:MOVE]; }
- (NSDragOperation)draggingEntered:(id<NSDraggingInfo>)drag { return NSDragOperationCopy; }
- (BOOL)performDragOperation:(id<NSDraggingInfo>)drag {
    for (NSURL *url in [drag.draggingPasteboard readObjectsForClasses:@[NSURL.class] options:@{NSPasteboardURLReadingFileURLsOnlyKey: @YES}]) tell(FILE_AT, (int32_t[]){0}, 1, url.path);
    return YES;
}
- (void)mouseExited:(NSEvent *)e { tell(LEAVE, NULL, 0, nil); }

- (void)scrollWheel:(NSEvent *)e {
    // A trackpad speaks in points, a wheel in notches. One of our lines is 22 points down
    if (e.phase == NSEventPhaseBegan) wheel = 0;
    wheel -= e.hasPreciseScrollingDeltas ? e.scrollingDeltaY / 22 : e.scrollingDeltaY * 3;
    int lines = (int)wheel;
    if (!lines) return;
    wheel -= lines;
    NSPoint p = [self convertPoint:e.locationInWindow fromView:nil];
    int k = self.scale;
    tell(WHEEL, (int32_t[]){(int)(p.x * k), (int)(p.y * k), lines}, 3, nil);
}

// ---------------------------------------------------------------- the keyboard

static int named(unsigned short code) {
    switch (code) {
        case 36: case 76: return ENTER;
        case 48: return TAB;
        case 53: return ESCAPE;
        case 51: return BACK;
        case 117: return DELETE;
        case 123: return LEFT;
        case 124: return RIGHT;
        case 126: return UP;
        case 125: return DOWN;
        case 115: return HOME;
        case 119: return END;
        case 116: return PAGE_UP;
        case 121: return PAGE_DOWN;
        case 122: return FUNCTION + 1;
        case 120: return FUNCTION + 2;
        case 99: return FUNCTION + 3;
        case 97: return FUNCTION + 6;
        default: return TEXT;
    }
}

- (void)keyDown:(NSEvent *)e {
    if (marked) {  // An input method is in the middle of a letter
        [self interpretKeyEvents:@[e]];
        return;
    }
    BOOL command = e.modifierFlags & NSEventModifierFlagCommand, option = e.modifierFlags & NSEventModifierFlagOption;
    int code = named(e.keyCode), mods = mods_of(e), shift = mods & SHIFT;
    if (code != TEXT) {
        // Text moves the way it does in every Mac app: Option by word, Command to the end
        if (command && option) return key(code, shift | ALT, nil);
        if (command && code == LEFT) return key(HOME, shift, nil);
        if (command && code == RIGHT) return key(END, shift, nil);
        if (command && code == UP) return key(HOME, shift | CTRL, nil);
        if (command && code == DOWN) return key(END, shift | CTRL, nil);
        if (option) mods = shift | CTRL;
        return key(code, mods, nil);
    }
    if (mods & CTRL) {
        // With Command every keyboard layout gives Latin letters
        NSString *text = [e charactersByApplyingModifiers:(command ? NSEventModifierFlagCommand : 0) | (shift ? NSEventModifierFlagShift : 0)];
        return key(TEXT, option ? shift | ALT : mods, text);
    }
    [self interpretKeyEvents:@[e]];  // Dead keys and input methods; it comes back as insertText
}

- (void)insertText:(id)text replacementRange:(NSRange)range {
    marked = nil;
    NSString *s = [text isKindOfClass:NSAttributedString.class] ? [text string] : text;
    if (s.length) key(TEXT, 0, s);
}
- (void)doCommandBySelector:(SEL)selector {}
- (void)setMarkedText:(id)text selectedRange:(NSRange)selected replacementRange:(NSRange)range {
    NSString *s = [text isKindOfClass:NSAttributedString.class] ? [text string] : text;
    marked = s.length ? s : nil;
}
- (void)unmarkText { marked = nil; }
- (NSRange)selectedRange { return NSMakeRange(0, 0); }
- (NSRange)markedRange { return marked ? NSMakeRange(0, marked.length) : NSMakeRange(NSNotFound, 0); }
- (BOOL)hasMarkedText { return marked != nil; }
- (NSAttributedString *)attributedSubstringForProposedRange:(NSRange)range actualRange:(NSRangePointer)actual { return nil; }
- (NSArray<NSAttributedStringKey> *)validAttributesForMarkedText { return @[]; }
- (NSRect)firstRectForCharacterRange:(NSRange)range actualRange:(NSRangePointer)actual { return [self.window convertRectToScreen:NSMakeRect(80, self.bounds.size.height - 60, 1, 20)]; }
- (NSUInteger)characterIndexForPoint:(NSPoint)point { return NSNotFound; }
@end

// ---------------------------------------------------------------- the app

@interface CurlewApp : NSObject <NSApplicationDelegate, NSWindowDelegate>
@end

@implementation CurlewApp {
    NSWindow *window;
    CurlewView *view;
    BOOL leaving;
}

/// A menu row is a key: Curlew does the work, as if it had been typed.
- (void)press:(NSMenuItem *)item {
    NSArray *k = item.representedObject;
    key([k[0] intValue], [k[1] intValue], k[2]);
}

/// AppKit only tells Shift apart when the letter is a capital.
static void row(NSMenu *menu, NSString *title, NSString *letter, NSEventModifierFlags flags, int code, int mods, NSString *text) {
    NSMenuItem *i = [menu addItemWithTitle:title action:@selector(press:) keyEquivalent:flags & NSEventModifierFlagShift ? letter.uppercaseString : letter];
    i.keyEquivalentModifierMask = flags;
    i.target = NSApp.delegate;
    i.representedObject = @[@(code), @(mods), text];
}

static NSMenu *menu(NSString *title) {
    NSMenuItem *holder = [NSApp.mainMenu addItemWithTitle:title action:nil keyEquivalent:@""];
    holder.submenu = [[NSMenu alloc] initWithTitle:title];
    return holder.submenu;
}

- (void)menus {
    const NSEventModifierFlags cmd = NSEventModifierFlagCommand, more = cmd | NSEventModifierFlagShift, opt = cmd | NSEventModifierFlagOption;
    NSApp.mainMenu = [NSMenu new];
    NSMenu *m = menu(@"Curlew");
    [m addItemWithTitle:@"About Curlew" action:@selector(orderFrontStandardAboutPanel:) keyEquivalent:@""];
    row(m, @"Check for Updates…", @"", 0, FUNCTION + 99, 0, @"");
    [m addItem:NSMenuItem.separatorItem];
    row(m, @"Settings…", @",", cmd, TEXT, CTRL, @",");
    [m addItem:NSMenuItem.separatorItem];
    [m addItemWithTitle:@"Hide Curlew" action:@selector(hide:) keyEquivalent:@"h"];
    [m addItemWithTitle:@"Hide Others" action:@selector(hideOtherApplications:) keyEquivalent:@"h"].keyEquivalentModifierMask = opt;
    [m addItemWithTitle:@"Show All" action:@selector(unhideAllApplications:) keyEquivalent:@""];
    [m addItem:NSMenuItem.separatorItem];
    [m addItemWithTitle:@"Quit Curlew" action:@selector(terminate:) keyEquivalent:@"q"];

    m = menu(@"Request");
    row(m, @"New", @"n", cmd, TEXT, CTRL, @"n");
    row(m, @"Open…", @"p", cmd, TEXT, CTRL, @"p");
    row(m, @"Save", @"s", cmd, TEXT, CTRL, @"s");
    row(m, @"Save As…", @"s", more, TEXT, CTRL | SHIFT, @"s");
    row(m, @"Rename or Move…", @"", 0, FUNCTION + 2, 0, @"");
    row(m, @"New Folder…", @"n", more, TEXT, CTRL | SHIFT, @"n");
    [m addItem:NSMenuItem.separatorItem];
    row(m, @"Import…", @"o", cmd, TEXT, CTRL, @"o");
    row(m, @"Export All…", @"o", more, TEXT, CTRL | SHIFT, @"o");
    [m addItem:NSMenuItem.separatorItem];
    row(m, @"Send", @"\r", cmd, ENTER, CTRL, @"");
    row(m, @"Send All in Folder…", @"s", opt, TEXT, ALT, @"s");
    row(m, @"Choose Method…", @"m", opt, TEXT, ALT, @"m");
    row(m, @"Choose Environment…", @"e", cmd, TEXT, CTRL, @"e");
    row(m, @"Edit Variables…", @"e", more, TEXT, CTRL | SHIFT, @"e");
    [m addItem:NSMenuItem.separatorItem];
    row(m, @"Insert Variable", @"v", opt, TEXT, ALT, @"v");
    row(m, @"Add Header", @"a", opt, TEXT, ALT, @"a");
    row(m, @"Add Query Parameter", @"p", opt, TEXT, ALT, @"p");
    row(m, @"Authorization…", @"l", opt, TEXT, ALT, @"l");
    row(m, @"Type of the Body…", @"t", opt, TEXT, ALT, @"t");
    row(m, @"Format the Body", @"j", opt, TEXT, ALT, @"j");
    row(m, @"Turn Header Off or On", @"/", cmd, TEXT, CTRL, @"/");
    row(m, @"Copy Request As…", @"c", opt, TEXT, ALT, @"c");
    [m addItem:NSMenuItem.separatorItem];
    row(m, @"History…", @"h", more, TEXT, CTRL, @"h");
    row(m, @"Older in the History", [NSString stringWithFormat:@"%C", (unichar)NSUpArrowFunctionKey], opt, UP, ALT, @"");
    row(m, @"Newer in the History", [NSString stringWithFormat:@"%C", (unichar)NSDownArrowFunctionKey], opt, DOWN, ALT, @"");
    [m addItem:NSMenuItem.separatorItem];
    row(m, @"Discard Changes", @"u", opt, TEXT, ALT, @"u");
    row(m, @"Close Tab", @"w", cmd, TEXT, CTRL, @"w");
    row(m, @"Bring Back Closed Tab", @"t", more, TEXT, CTRL | SHIFT, @"t");
    row(m, @"Next Tab", @"]", more, TEXT, CTRL | SHIFT, @"]");
    row(m, @"Previous Tab", @"[", more, TEXT, CTRL | SHIFT, @"[");

    m = menu(@"Edit");
    row(m, @"Undo", @"z", cmd, TEXT, CTRL, @"z");
    row(m, @"Redo", @"z", more, TEXT, CTRL | SHIFT, @"z");
    [m addItem:NSMenuItem.separatorItem];
    row(m, @"Cut", @"x", cmd, TEXT, CTRL, @"x");
    row(m, @"Copy", @"c", cmd, TEXT, CTRL, @"c");
    row(m, @"Copy as cURL", @"c", more, TEXT, CTRL | SHIFT, @"c");
    row(m, @"Copy the Answer", @"b", more, TEXT, CTRL | SHIFT, @"b");
    row(m, @"Paste", @"v", cmd, TEXT, CTRL, @"v");
    row(m, @"Select All", @"a", cmd, TEXT, CTRL, @"a");
    [m addItem:NSMenuItem.separatorItem];
    row(m, @"Find in the Answer…", @"f", cmd, TEXT, CTRL, @"f");
    row(m, @"Find Next", @"g", cmd, FUNCTION + 3, 0, @"");
    row(m, @"Find Previous", @"g", more, FUNCTION + 3, SHIFT, @"");

    m = menu(@"View");
    row(m, @"All Commands…", @"k", cmd, TEXT, CTRL, @"k");
    row(m, @"Show or Hide the List", @"b", cmd, TEXT, CTRL, @"b");
    row(m, @"Edit as Text or in Parts", @"g", opt, TEXT, ALT, @"g");
    row(m, @"Show or Hide the Answer", @"r", opt, TEXT, ALT, @"r");
    row(m, @"Answer Headers", @"i", cmd, TEXT, CTRL, @"i");
    row(m, @"Answer as Received", @"r", cmd, TEXT, CTRL, @"r");
    row(m, @"Wrap Long Lines", @"z", opt, TEXT, ALT, @"z");
    row(m, @"Light or Dark", @"d", more, TEXT, CTRL | SHIFT, @"d");

    m = menu(@"Window");
    [m addItemWithTitle:@"Minimize" action:@selector(performMiniaturize:) keyEquivalent:@"m"];
    [m addItemWithTitle:@"Zoom" action:@selector(performZoom:) keyEquivalent:@""];
    NSApp.windowsMenu = m;

    m = menu(@"Help");
    row(m, @"Keyboard Shortcuts", @"", 0, TEXT, CTRL, @"k");
    NSApp.helpMenu = m;
}

- (void)applicationDidFinishLaunching:(NSNotification *)note {
    heard = [NSMutableArray new];
    arrived = [NSCondition new];
    [self menus];
    tell(HELLO, (int32_t[]){NSScreen.mainScreen.backingScaleFactor >= 1.5 ? 2 : 1}, 1, nil);
    tell_look();
    [NSDistributedNotificationCenter.defaultCenter addObserverForName:@"AppleInterfaceThemeChangedNotification" object:nil queue:NSOperationQueue.mainQueue usingBlock:^(NSNotification *news) {
        // The new setting can be a moment behind the news
        dispatch_after(dispatch_time(DISPATCH_TIME_NOW, 100 * NSEC_PER_MSEC), dispatch_get_main_queue(), ^{ tell_look(); });
    }];
    [NSThread detachNewThreadWithBlock:^{ [self listen]; }];
}

/// Does the next thing Curlew said, if it isn't done yet.
static void hear(void) {
    // A picture goes as soon as it's shown, not with the next event
    @autoreleasepool {
        [arrived lock];
        NSArray *next = heard.firstObject;
        if (next) [heard removeObjectAtIndex:0];
        [arrived unlock];
        if (next) [(id)NSApp.delegate obey:[next[0] unsignedIntValue] with:next[1]];
    }
}

/// Reads on its own thread, so neither side ever waits for the other to read.
- (void)listen {
    uint32_t head[2];
    while (get(head, sizeof head)) {
        @autoreleasepool {
            uint32_t kind = head[0];
            NSMutableData *data = [NSMutableData new];
            if (kind == DRAW) { if (![view take:head[1]]) break; }
            else {
                data.length = head[1];
                if (!get(data.mutableBytes, head[1])) break;
            }
            [arrived lock];
            [heard addObject:@[@(kind), data]];
            [arrived signal];
            [arrived unlock];
            // The first picture comes right after the window, and needs it
            if (kind == OPEN) dispatch_sync(dispatch_get_main_queue(), ^{ hear(); });
            else dispatch_async(dispatch_get_main_queue(), ^{ hear(); });
        }
    }
    shutdown(wire, SHUT_RDWR);
    dispatch_async(dispatch_get_main_queue(), ^{ [self end]; });
}

- (void)obey:(uint32_t)kind with:(NSData *)data {
    NSString *text = kind == TITLE || kind == COPY || kind == MENU || kind == ASK_FILE ? [[NSString alloc] initWithData:data encoding:NSUTF8StringEncoding] : nil;
    switch (kind) {
        case OPEN: [self open:data.bytes]; break;
        case DRAW: [view turn]; break;
        case TITLE: window.title = text ?: @"Curlew"; break;
        case COPY:
            [NSPasteboard.generalPasteboard clearContents];
            [NSPasteboard.generalPasteboard setString:text ?: @"" forType:NSPasteboardTypeString];
            break;
        case CURSOR: if (data.length >= 4) [view point:*(const int32_t *)data.bytes]; break;
        case REST: [view rest]; break;
        case TABS: if (data.length >= 16) memcpy(view->tabs, data.bytes, 16); break;
        case MENU: [view performSelector:@selector(menu:) withObject:text ?: @"" afterDelay:0]; break;  // Its own loop would hold up this queue
        case ASK_FILE: {
            BOOL save = [text hasPrefix:@"s"];
            NSSavePanel *panel = save ? [NSSavePanel savePanel] : [NSOpenPanel openPanel];
            if (save) panel.nameFieldStringValue = [text substringFromIndex:1];
            else panel.message = @"A Postman collection or environment";
            [panel beginSheetModalForWindow:window completionHandler:^(NSModalResponse done) {
                if (done == NSModalResponseOK) tell(FILE_AT, (int32_t[]){save}, 1, panel.URL.path);
            }];
            break;
        }
        case PASTE: {
            NSString *got = [NSPasteboard.generalPasteboard stringForType:NSPasteboardTypeString];
            if (got) tell(PASTED, NULL, 0, got);
            break;
        }
    }
}

/// Width, height and the smallest of both, in points.
- (void)open:(const int32_t *)n {
    NSWindowStyleMask style = NSWindowStyleMaskTitled | NSWindowStyleMaskClosable | NSWindowStyleMaskMiniaturizable | NSWindowStyleMaskResizable | NSWindowStyleMaskFullSizeContentView;
    window = [[NSWindow alloc] initWithContentRect:NSMakeRect(0, 0, n[0], n[1]) styleMask:style backing:NSBackingStoreBuffered defer:NO];
    window.releasedWhenClosed = NO;
    window.delegate = self;
    window.titlebarAppearsTransparent = YES;
    window.titleVisibility = NSWindowTitleHidden;  // The tabs say it
    window.tabbingMode = NSWindowTabbingModeDisallowed;
    window.contentMinSize = NSMakeSize(n[2], n[3]);
    view = [[CurlewView alloc] initWithFrame:NSMakeRect(0, 0, n[0], n[1])];
    [view registerForDraggedTypes:@[NSPasteboardTypeFileURL]];
    // Our own layer, so AppKit keeps no picture of its own
    view.layer = [CALayer layer];
    view.layer.contentsGravity = kCAGravityTopLeft;
    view.wantsLayer = YES;
    window.contentView = view;
    [window makeFirstResponder:view];
    [window center];
    [window setFrameAutosaveName:@"Curlew"];
    [view tellSize];
    [window makeKeyAndOrderFront:nil];
    [NSApp activateIgnoringOtherApps:YES];
}

- (void)windowDidBecomeKey:(NSNotification *)note { tell(FOCUS, NULL, 0, nil); }

/// Curlew decides, because there may be unsaved changes.
- (BOOL)windowShouldClose:(NSWindow *)w {
    tell(CLOSE, NULL, 0, nil);
    return NO;
}

- (NSApplicationTerminateReply)applicationShouldTerminate:(NSApplication *)app {
    if (leaving) return NSTerminateLater;
    leaving = YES;
    tell(CLOSE, NULL, 0, nil);
    // No goodbye soon means Curlew is asking about unsaved changes
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW, NSEC_PER_SEC / 2), dispatch_get_main_queue(), ^{
        self->leaving = NO;
        [NSApp replyToApplicationShouldTerminate:NO];
    });
    return NSTerminateLater;
}

- (void)end {
    [window orderOut:nil];
    if (leaving) [NSApp replyToApplicationShouldTerminate:YES];
    [NSApp stop:nil];
    // The loop only looks at stop after an event
    [NSApp postEvent:[NSEvent otherEventWithType:NSEventTypeApplicationDefined location:NSZeroPoint modifierFlags:0 timestamp:0 windowNumber:0 context:nil subtype:0 data1:0 data2:0] atStart:YES];
}
@end

// ---------------------------------------------------------------- what Curlew calls

/// Curlew's end of the wire, or -1.
int32_t curlew_mac_start(void) {
    int ends[2];
    if (socketpair(AF_UNIX, SOCK_STREAM, 0, ends) != 0) return -1;
    int size = 1 << 20, yes = 1;
    for (int i = 0; i < 2; i++) {
        fcntl(ends[i], F_SETFD, FD_CLOEXEC);
        setsockopt(ends[i], SOL_SOCKET, SO_SNDBUF, &size, sizeof size);
        setsockopt(ends[i], SOL_SOCKET, SO_RCVBUF, &size, sizeof size);
        setsockopt(ends[i], SOL_SOCKET, SO_NOSIGPIPE, &yes, sizeof yes);
    }
    wire = ends[0];
    return ends[1];
}

/// Runs the app until Curlew closes its end. Only the main thread may do this.
void curlew_mac_run(void) {
    @autoreleasepool {
        [NSUserDefaults.standardUserDefaults registerDefaults:@{@"ApplePressAndHoldEnabled": @NO}];  // Holding a key repeats it
        static CurlewApp *app;
        app = [CurlewApp new];
        NSApplication.sharedApplication.delegate = app;
        [NSApp setActivationPolicy:NSApplicationActivationPolicyRegular];
        [NSApp run];
    }
}

/// The bytes are about to be freed, and malloc would keep the pages of such a large block for good. Their contents are lost.
void curlew_mac_forget(void *bytes, size_t n) {
    uintptr_t page = (uintptr_t)getpagesize(), from = ((uintptr_t)bytes + page - 1) & ~(page - 1), to = ((uintptr_t)bytes + n) & ~(page - 1);
    // New empty pages in their place. madvise(MADV_FREE_REUSABLE) gives them back too, but once malloc uses them
    // again they'd be missing from what the system says we use
    if (to > from) mmap((void *)from, to - from, PROT_READ | PROT_WRITE, MAP_FIXED | MAP_ANON | MAP_PRIVATE, VM_MAKE_TAG(VM_MEMORY_MALLOC_LARGE), 0);
}

/// Whether Finder or the Dock started us, rather than a terminal.
int32_t curlew_mac_from_finder(void) { return NSBundle.mainBundle.bundleIdentifier != nil && !isatty(0) && getppid() == 1; }

// ---------------------------------------------------------------- news about files

// Linux's inotify, as far as src/window/watch.blood uses it: a pipe that has something to read when files change
static int news = -1;

static void changed(ConstFSEventStreamRef s, void *info, size_t count, void *paths, const FSEventStreamEventFlags flags[], const FSEventStreamEventId ids[]) {
    (void)!write(news, "!", 1);
}

int inotify_init1(int flags) {
    int ends[2];
    if (pipe(ends) != 0) return -1;
    for (int i = 0; i < 2; i++) {
        fcntl(ends[i], F_SETFL, O_NONBLOCK);
        fcntl(ends[i], F_SETFD, FD_CLOEXEC);
    }
    // A file can still change while the window goes away
    fcntl(ends[1], F_SETNOSIGPIPE, 1);
    news = ends[1];
    return ends[0];
}

int inotify_add_watch(int fd, const char *path, uint32_t mask) {
    static NSMutableArray<NSString *> *known;
    if (access(path, F_OK) != 0) return -1;
    @autoreleasepool {
        if (!known) known = [NSMutableArray new];
        NSString *folder = [@(path) stringByAppendingString:@"/"];
        // Unlike inotify this also hears about folders inside
        for (NSString *k in known) if ([folder hasPrefix:k]) return 0;
        [known addObject:folder];
        FSEventStreamRef s = FSEventStreamCreate(NULL, changed, NULL, (__bridge CFArrayRef)@[@(path)], kFSEventStreamEventIdSinceNow, 0.05, kFSEventStreamCreateFlagFileEvents | kFSEventStreamCreateFlagNoDefer);
        if (!s) return -1;
        FSEventStreamSetDispatchQueue(s, dispatch_get_global_queue(QOS_CLASS_UTILITY, 0));
        FSEventStreamStart(s);
    }
    return 0;
}
