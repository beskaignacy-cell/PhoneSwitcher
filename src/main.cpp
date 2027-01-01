#include "menu.hpp"

namespace {
HMODULE module;
Menu menu;
volatile LONG toggleKey=0, capture=0;
volatile LONG head=0, tail=0;
int keys[16]{};

// Single producer (game keyboard), single consumer (Script Hook script).
void keyboard(DWORD key,WORD,BYTE,BOOL,BOOL alt,BOOL held,BOOL released) {
    if(alt || held || released || !toggleKey) return;
    if(key!=(DWORD)toggleKey) {
        if(!capture) return;
        switch(key) {
            case VK_UP: case VK_DOWN: case VK_LEFT: case VK_RIGHT:
            case VK_RETURN: case VK_ESCAPE: case VK_BACK: case 'R': break;
            default: return;
        }
    }
    const LONG next=(head+1)%16;
    if(next==tail)return;
    keys[head]=(int)key;
    InterlockedExchange(&head,next);
}
int nextKey() {
    if(InterlockedCompareExchange(&head,0,0)==tail) return 0;
    int k=keys[tail];
    InterlockedExchange(&tail,(tail+1)%16);
    return k;
}

constexpr int white=0xF5F7FB, soft=0xB9C1D0, mint=0x84E7C3, ink=0x111720;
struct Canvas {
    float aspect;
    float x(float u) const {return (80.f+u)/(1080.f*aspect);}
    float y(float v) const {return (208.f+v)/1080.f;}
    void box(float u,float v,float w,float h,int c,int alpha=255) const {
        call(0x3A618A217E5154F0ULL,x(u+w*.5f),y(v+h*.5f),w/(1080.f*aspect),h/1080.f,
             c>>16,(c>>8)&255,c&255,alpha,0);
    }
    void label(float u,float v,const char* s,float size,int c,bool center=false,int font=0) const {
        call(0x66E0276CC5F6B9DAULL,font);
        call(0x07C837F9A01C34C9ULL,0.f,size);
        call(0xBE6B23FFA53FB442ULL,c>>16,(c>>8)&255,c&255,255);
        call(0xC02F4DBFB51D988BULL,(int)center);
        call(0x25FBB336DF1804CBULL,"STRING");
        call(0x6C188BE134E074AAULL,s);
        call(0xCD015E5BB0D96A57ULL,x(u),y(v),0);
    }
    void phone(Model& m) const {
        if(m.texture==-2) {
            char file[MAX_PATH];
            snprintf(file,sizeof(file),"%s\\previews\\%s.png",menu.directory,m.id);
            m.texture=GetFileAttributesA(file)==INVALID_FILE_ATTRIBUTES?-1:createTexture(file);
        }
        if(m.texture>=0) {
            const float size=126.f/(1080.f*aspect);
            drawTexture(m.texture,0,40,36,size,2.f*size,.5f,.5f,x(641),y(235),0.f,aspect,1.f,1.f,1.f,1.f);
        } else {
            box(592,130,98,208,m.rgb);
            box(605,143,25,25,ink);
        }
    }
};
void paint() {
    Canvas c{aspectRatio()};
    Model& current=menu.models[menu.edited[menu.row]];
    c.box(0,0,760,568,0x10151F,248);
    c.box(0,0,760,5,mint);
    c.label(28,18,"Phone Switcher",.65f,white,false,4);
    c.box(678,28,54,34,0x303947);
    c.label(705,29,menu.keyLabel,.34f,mint,true);
    c.box(28,83,704,1,0x394150);
    c.label(42,102,menu.tr("POSTAĆ","CHARACTER"),.29f,soft);
    c.label(247,102,menu.tr("TELEFON","PHONE"),.29f,soft);
    for(int r=0;r<ROWS;r++) {
        const float y=144.f+r*68.f;
        const bool active=r==menu.row;
        const int fg=active?ink:white;
        const Model& m=menu.models[menu.edited[r]];
        c.box(24,y,490,60,active?mint:0x202835);
        c.label(42,y+12,r==3?menu.tr("Pozostali","Other NPCs"):names[r],.36f,fg);
        c.box(216,y+21,18,18,m.rgb);
        c.label(247,y+12,m.label,.36f,fg);
        if(active) {
            c.label(189,y+9,"<",.41f,ink,true);
            c.label(488,y+9,">",.41f,ink,true);
        }
        if(menu.edited[r]!=menu.saved[r])c.box(24,y,5,60,0xFFBA60);
    }
    c.box(534,103,214,306,0x1B222F);
    c.box(556,399,170,3,current.rgb);
    c.phone(current);
    c.label(641,363,current.color,.34f,white,true);
    const char* status=nullptr;
    int color=mint;
    if(menu.notice==Menu::Error) {
        status=menu.tr("Błąd zapisu. Sprawdź dostęp do pliku phones.ini.","Save failed. Check access to phones.ini.");
        color=0xFF9499;
    } else if(menu.notice==Menu::Reset) {
        status=menu.tr("Domyślne modele wybrane. Zapisz klawiszem Enter.","Defaults selected. Press Enter to save.");
    } else if(menu.changed()) {
        status=menu.standalone
            ?menu.tr("Zapisz wybór. Po wyjściu użyj PhoneSwitcher.cmd.","Save your choices. After exiting, run PhoneSwitcher.cmd.")
            :menu.tr("Zapisz wybór. Modele zmienią się po restarcie gry.","Save your choices. Models change on game restart.");
        color=0xFFCA88;
    } else if(menu.pending()) {
        status=menu.standalone
            ?menu.tr("Zapisano. Zamknij grę i wybierz 1 w PhoneSwitcher.cmd.","Saved. Exit GTA V and choose 1 in PhoneSwitcher.cmd.")
            :menu.tr("Zapisano. Uruchom GTA V ponownie, aby zmienić telefony.","Saved. Restart GTA V to apply your phones.");
    } else {
        status=menu.tr("Te telefony są już aktywne.","These phones are active.");
    }
    c.label(28,429,status,.34f,color);
    c.box(28,481,704,1,0x394150);
    c.label(28,493,menu.tr("Góra / dół    Postać           Lewo / prawo    Telefon",
                          "Up / down    Character           Left / right    Phone"),.32f,soft);
    c.label(28,526,menu.tr("Enter    Zapisz           R    Domyślne           Esc    Zamknij",
                          "Enter    Save           R    Defaults           Esc    Close"),.32f,white);
}
bool available() {
#ifdef SWITCHER_TEST
    return !(int)call(0xD83C2B94E7508980ULL);
#else
    DWORD pid=0;
    GetWindowThreadProcessId(GetForegroundWindow(),&pid);
    return pid==GetCurrentProcessId()
        && !(int)call(0xD83C2B94E7508980ULL)  // network session
        && !(int)call(0xB0034A223497FFCBULL)  // pause menu
        && !(int)call(0x991251AFC3981F84ULL)  // cutscene
        && !(int)call(0xD9D2CFFF49FAB35FULL)  // player switch
        && !(int)call(0xB16FCE9DDC7BA182ULL); // faded screen
#endif
}
void frame() {
    int k=nextKey();
    if(!k&&!menu.open)return;
    if(!available()) {
        menu.dismiss();
        InterlockedExchange(&capture,0);
        InterlockedExchange(&tail,head);
        return;
    }
    // Only the menu's navigation controls, only while using the menu.
    constexpr int controls[]={27,45,172,173,174,175,176,177,187,188,189,190,191,194,199,200,201,202};
    for(int control:controls)call(0xFE99B66D079CF6BCULL,0,control,1);
    while(k) {
        menu.input(k);
        k=nextKey();
    }
    InterlockedExchange(&capture,menu.open?1:0);
    if(menu.open)paint();
}
void scriptMain() {
    InterlockedExchange(&toggleKey,0);
    InterlockedExchange(&capture,0);
    InterlockedExchange(&tail,head);
    char path[MAX_PATH]{};
    DWORD n=GetModuleFileNameA(module,path,sizeof(path));
    if(n==0||n>=sizeof(path))return;
    char* file=strrchr(path,'\\');
    if(!file || file-path+16>=(int)sizeof(path))return;
    strcpy(file+1,"PhoneSwitcher");
    if(!menu.init(path))return;
    InterlockedExchange(&toggleKey,menu.key);
    for(;;) {
        scriptWait(0);
        frame();
    }
}
}
#ifndef SWITCHER_TEST
BOOL APIENTRY DllMain(HMODULE h,DWORD reason,LPVOID) {
    if(reason==DLL_PROCESS_ATTACH) {
        module=h;
        keyboardHandlerRegister(keyboard);
        scriptRegister(h,scriptMain);
    } else if(reason==DLL_PROCESS_DETACH) {
        InterlockedExchange(&toggleKey,0);
        keyboardHandlerUnregister(keyboard);
        scriptUnregister(h);
    }
    return TRUE;
}
#endif
