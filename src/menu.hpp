#pragma once
#include "hook.hpp"
#include <stdio.h>
#include <stdlib.h>

// Plain state is shared by the ASI and the standalone menu tests.
constexpr int ROWS=4, MAX_MODELS=64;
constexpr const char* names[ROWS]={"Michael","Franklin","Trevor","NPC"};
constexpr const char* initial[ROWS]={"burgundy18pro","orange17pro","black17","pink15"};
struct Model {
    char id[49], label[52], color[44];
    int rgb, texture;
};
struct Menu {
    Model models[MAX_MODELS]{};
    char directory[MAX_PATH]{}, keyLabel[8]{};
    int count=0, row=0, key=VK_F7;
    bool pl=false, open=false, standalone=false;
    int edited[ROWS]{}, saved[ROWS]{}, applied[ROWS]{};
    enum Notice { Normal, Saved, Error, Reset } notice=Normal;
    const char* tr(const char* polish,const char* english) const {return pl?polish:english;}

    static bool validId(const char* s) {
        if (!s[0] || s[0]=='_' || s[0]=='-' || strlen(s)>48) return false;
        for (;*s;s++) if (!((*s>='a'&&*s<='z')||(*s>='0'&&*s<='9')||*s=='_'||*s=='-')) return false;
        return true;
    }
    static int binding(const char* s) {
        if (s[0]>='A'&&s[0]<='Z'&&!s[1]&&s[0]!='R') return s[0];
        if (s[0]=='F'&&s[1]) {
            char* end=nullptr;
            long n=strtol(s+1,&end,10);
            if (*end=='\0'&&n>=1&&n<=12) return VK_F1+(int)n-1;
        }
        return VK_F7;
    }
    void read(const char* file,const char* group,const char* field,const char* fallback,char* out,int n) const {
        char path[MAX_PATH];
        snprintf(path,sizeof(path),"%s\\%s",directory,file);
        GetPrivateProfileStringA(group,field,fallback,out,n,path);
    }
    int find(const char* id) const {
        for(int i=0;i<count;i++) if(!strcmp(id,models[i].id)) return i;
        return -1;
    }
    int defaultFor(int r) const {
        int i=find(initial[r]);
        return i>=0?i:0;
    }
    int choice(const char* file,int r) const {
        char id[64];
        read(file,"Phones",names[r],initial[r],id,sizeof(id));
        int i=find(id);
        return i>=0?i:defaultFor(r);
    }
    bool init(const char* folder) {
        open=false; row=0; notice=Normal;
        if(strlen(folder)>MAX_PATH-72) return false;
        strcpy(directory,folder);
        char marker[MAX_PATH];
        snprintf(marker,sizeof(marker),"%s\\installation.id",directory);
        standalone=GetFileAttributesA(marker)!=INVALID_FILE_ATTRIBUTES;
        char s[64];
        read("settings.ini","Menu","Key","F7",s,sizeof(s));
        CharUpperBuffA(s,(DWORD)strlen(s));
        key=binding(s);
        if(key>=VK_F1) snprintf(keyLabel,sizeof(keyLabel),"F%d",key-VK_F1+1);
        else snprintf(keyLabel,sizeof(keyLabel),"%c",key);
        read("settings.ini","Menu","Language","EN",s,sizeof(s));
        pl=!lstrcmpiA(s,"PL");
        read("catalog.ini","Catalog","Count","0",s,sizeof(s));
        int total=atoi(s);
        if(total<1||total>MAX_MODELS) return false;
        count=0;
        for(int i=1;i<=total;i++) {
            Model& m=models[count];
            char index[8]; snprintf(index,sizeof(index),"%d",i);
            read("catalog.ini","Catalog",index,"",m.id,sizeof(m.id));
            if(!validId(m.id)||find(m.id)>=0) return false;
            read("catalog.ini",m.id,"Name",m.id,m.label,sizeof(m.label));
            read("catalog.ini",m.id,pl?"Polish":"English","",m.color,sizeof(m.color));
            read("catalog.ini",m.id,"Color","84E7C3",s,sizeof(s));
            m.rgb=(int)strtoul(s,nullptr,16)&0xffffff;
            m.texture=-2;
            count++;
        }
        for(int i=0;i<ROWS;i++) {
            edited[i]=saved[i]=choice("phones.ini",i);
            applied[i]=choice("applied.ini",i);
        }
        return true;
    }
    bool changed() const { return memcmp(edited,saved,sizeof(saved))!=0; }
    bool pending() const { return memcmp(saved,applied,sizeof(saved))!=0; }
    bool save() {
        char path[MAX_PATH],tmp[MAX_PATH],buf[512];
        snprintf(path,sizeof(path),"%s\\phones.ini",directory);
        snprintf(tmp,sizeof(tmp),"%s\\phones.ini.tmp",directory);
        const int size=snprintf(buf,sizeof(buf),"[Phones]\r\nMichael=%s\r\nFranklin=%s\r\nTrevor=%s\r\nNPC=%s\r\n",
            models[edited[0]].id,models[edited[1]].id,models[edited[2]].id,models[edited[3]].id);
        if(size<=0||size>=(int)sizeof(buf))return false;
        HANDLE f=CreateFileA(tmp,GENERIC_WRITE,0,nullptr,CREATE_ALWAYS,FILE_ATTRIBUTE_NORMAL,nullptr);
        if(f==INVALID_HANDLE_VALUE)return false;
        DWORD n=0;
        bool ok=WriteFile(f,buf,(DWORD)size,&n,nullptr)&&n==(DWORD)size&&FlushFileBuffers(f);
        CloseHandle(f);
        if(!ok||!MoveFileExA(tmp,path,MOVEFILE_REPLACE_EXISTING|MOVEFILE_WRITE_THROUGH)) {
            DeleteFileA(tmp);
            return false;
        }
        memcpy(saved,edited,sizeof(saved));
        return true;
    }
    void dismiss() {
        open=false;
        notice=Normal;
        memcpy(edited,saved,sizeof(saved));
    }
    void input(int k) {
        if(k==key) {
            if(open)dismiss();
            else {open=true;notice=Normal;}
            return;
        }
        if(!open)return;
        notice=Normal;
        switch(k) {
            case VK_BACK: case VK_ESCAPE:dismiss();break;
            case VK_UP: row=(row+ROWS-1)%ROWS;break;
            case VK_DOWN: row=(row+1)%ROWS;break;
            case VK_LEFT: edited[row]=(edited[row]+count-1)%count;break;
            case VK_RIGHT: edited[row]=(edited[row]+1)%count;break;
            case VK_RETURN: notice=save()?Saved:Error;break;
            case 'R':
                for(int i=0;i<ROWS;i++)edited[i]=defaultFor(i);
                notice=Reset;
                break;
        }
    }
};
