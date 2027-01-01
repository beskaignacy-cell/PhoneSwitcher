#define SWITCHER_TEST
#include "../src/main.cpp"
#define assert(x) do { if(!(x)) { fprintf(stderr,"FAIL at line %d: %s\n",__LINE__,#x); exit(1); } } while(false)

static int draws, textures, blocked, network;
static uint64_t id;
void nativeInit(uint64_t hash) {id=hash;}
void nativePush64(uint64_t) {}
uint64_t* nativeCall() {
    static uint64_t result;
    result=0;
    if(id==0xD83C2B94E7508980ULL)result=network;
    if(id==0xFE99B66D079CF6BCULL)blocked++;
    return &result;
}
int createTexture(const char* png) {
    assert(GetFileAttributesA(png)!=INVALID_FILE_ATTRIBUTES);
    return ++textures;
}
void drawTexture(int tex,int,int,int,float w,float h,float,float,float x,float y,float,float,float,float,float,float) {
    assert(tex>0&&w>0&&h==2*w&&x>0&&x<1&&y>0&&y<1);
    draws++;
}
void scriptWait(DWORD) {abort();}
static void press(int key) {
    keyboard(key,1,0,0,0,0,0);
    frame();
}
int main(int argc,char** argv) {
    assert(argc==2 && menu.init(argv[1]) && menu.count==4);
    assert(menu.pl && menu.key==VK_F7 && !menu.changed() && !menu.pending());
    assert(!menu.standalone);
    assert(!strcmp(menu.models[0].color,"Różowy") && !strcmp(menu.models[2].color,"Pomarańczowy"));
    for(int r=0;r<4;r++)assert(!strcmp(menu.models[menu.edited[r]].id,initial[r]));
    assert(Menu::binding("I")=='I' && Menu::binding("F11")==VK_F11);
    assert(Menu::binding("R")==VK_F7 && Menu::binding("F15")==VK_F7);
    toggleKey=menu.key;
    press(VK_DOWN); press('I'); assert(!menu.open&&!blocked);
    keyboard(VK_F7,1,0,0,0,1,0);keyboard(VK_F7,1,0,0,0,0,1);frame();
    assert(!menu.open);
    network=1;press(VK_F7);assert(!menu.open&&!blocked);
    network=0;press(VK_F7);assert(menu.open&&draws==1&&blocked>0);
    press(VK_UP);assert(menu.row==3);press(VK_DOWN);assert(!menu.row);
    for(int r=0;r<4;r++) {
        assert(menu.row==r);
        int start=menu.edited[r];
        for(int i=1;i<=4;i++) {
            press(VK_RIGHT);
            assert(menu.edited[r]==(start+i)%4);
        }
        press(VK_LEFT);
        press(VK_DOWN);
    }
    assert(textures==4 && menu.changed());
    press(VK_BACK); assert(!menu.open&&!menu.changed());
    press(VK_F7);press(VK_RIGHT);press(VK_ESCAPE);assert(!menu.changed()&&!menu.open);
    press(VK_F7);press(VK_LEFT);press(VK_F7);assert(!menu.open&&!menu.changed());
    press(VK_F7);
    for(int r=0;r<4;r++) {press(VK_RIGHT);press(VK_DOWN);}
    press(VK_RETURN);assert(menu.pending()&&!menu.changed()&&menu.notice==Menu::Saved);
    Menu other{};
    char marker[MAX_PATH];
    snprintf(marker,sizeof(marker),"%s\\installation.id",argv[1]);
    HANDLE file=CreateFileA(marker,GENERIC_WRITE,0,nullptr,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,nullptr);
    assert(file!=INVALID_HANDLE_VALUE);
    CloseHandle(file);
    assert(other.init(argv[1]) && other.pending());
    assert(other.standalone && DeleteFileA(marker));
    for(int r=0;r<4;r++)assert(other.saved[r]==(other.defaultFor(r)+1)%4);
    press('R');assert(menu.changed());press(VK_RETURN);assert(!menu.changed()&&!menu.pending());
    assert(other.init(argv[1])&&!other.pending());
    press(VK_LEFT);network=1;frame();assert(!menu.open&&!menu.changed());
    int last=blocked;frame();assert(blocked==last);
    printf("OK: 4 roles x 4 phones, preview, input, save, reload, reset, discard, session guard.\n");
}
