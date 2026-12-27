#pragma once
#include <FL/Fl_Table.H>
#include <FL/Fl_Input.H>
#include <FL/Fl_Int_Input.H>
#include <FL/Fl_Multiline_Input.H>
#include <FL/Fl_Value_Slider.H>
#include <FL/Fl_Hold_Browser.H>
#include <FL/fl_ask.H>
#include <array>
#include <cmath>

namespace media {
using Call=int(*)(const char*,const char*,double*,void*,int);
static Call invoke=nullptr;
using Args=std::array<double,16>;
static bool call(const char* cmd, Args& args, const char* input="", std::string* result=nullptr, bool quiet=false){
    static std::vector<char> reply(1024*1024);
    if(!invoke)return false;
    if(invoke(cmd,input,args.data(),reply.data(),int(reply.size()))){
        if(!quiet)fl_alert("%s",reply.data());
        return false;
    }
    if(result)*result=reply.data();
    return true;
}

struct Sheet:Fl_Table {
    Sheet(int w,int h):Fl_Table(12,58,w,h){
        end();row_header(1);row_header_width(64);col_header(1);col_header_height(30);
        col_resize(1);col_resize_min(48);box(FL_THIN_DOWN_BOX);
    }
    void draw_cell(TableContext ctx,int r,int c,int X,int Y,int W,int H) override {
        if(ctx!=CONTEXT_CELL && ctx!=CONTEXT_COL_HEADER && ctx!=CONTEXT_ROW_HEADER)return;
        bool header=ctx!=CONTEXT_CELL;
        std::string value;
        if(ctx==CONTEXT_ROW_HEADER)value=std::to_string(r+1);
        else {
            Args p{double(header?-1:r),double(c)};
            if(!call("cell",p,"",&value,true))value="[Unavailable]";
        }
        fl_push_clip(X,Y,W,H);
        fl_color(header?::color(0xe3ecef):is_selected(r,c)?::color(0xccece3):r%2?::color(0xf6f9fb):FL_WHITE);
        fl_rectf(X,Y,W,H);
        fl_color(::color(0xd5dee2));fl_rect(X,Y,W,H);
        fl_font(header?FL_HELVETICA_BOLD:FL_HELVETICA,14);
        fl_color(::color(0x162f39));
        fl_draw(value.c_str(),X+7,Y,W-14,H,FL_ALIGN_LEFT|FL_ALIGN_INSIDE|FL_ALIGN_CLIP,nullptr,0);
        fl_pop_clip();
    }
};

static bool edit_text(const char* title,std::string& value,bool editable){
    Fl_Double_Window pane(550,270,title);
    Fl_Multiline_Input input(14,14,522,196);
    input.maximum_size(1048575);input.value(value.c_str());input.readonly(!editable);
    Fl_Button cancel(320,224,100,32,"Close"),set(432,224,104,32,"Apply");
    cancel.callback([](Fl_Widget*,void* p){((Fl_Window*)p)->hide();},&pane);
    bool accepted=false;
    set.callback([](Fl_Widget* w,void* p){*(bool*)p=true;w->window()->hide();},&accepted);
    if(!editable)set.hide();
    pane.end();modal(pane);
    if(accepted)value=input.value();
    return accepted;
}

struct Workspace;
struct Screen:Fl_Widget {
    Workspace& owner;
    RGB pixels;
    bool ready=false;
    int x0=0,y0=0,drag=-1;
    Screen(Workspace& v,int w,int h):Fl_Widget(12,58,w,h),owner(v){}
    void draw() override;
    int handle(int e) override;
};
struct Panel:Fl_Double_Window {
    Workspace* owner=nullptr;
    Panel(int w,int h):Fl_Double_Window(w,h){}
    int handle(int e) override;
};

struct Workspace {
    bool table,signal,dicom,editable,playing=false,dirty=false;
    Args dims;
    Panel win;
    Screen screen;
    Sheet sheet;
    Fl_Button back{12,13,36,32,"<"},next{52,13,36,32,">"},play{94,13,60,32,"Play"};
    Fl_Value_Input position{160,13,100,32},span{345,13,74,32,"Span (s)"},channel{535,13,70,32,"First channel"};
    Fl_Value_Input center{341,13,85,32,"Center"},width{500,13,84,32,"Width"};
    Fl_Check_Button volume{598,13,164,32,"3D reconstruction"};
    Fl_Button notes,undo,redo,save,close;
    Fl_Input label;
    Fl_Input search{65,13,350,32,"Find"};
    Fl_Button find{427,13,104,32,"Find next"};
    int found=-1;
    Fl_Button frame;
    Fl_Value_Slider slider,yaw,pitch;
    Fl_Box status;
    std::string title;
    int delay=100;
    Workspace(const char* type,const char* file,Args d,bool edit,int w,int h):
        table(!strcmp(type,"table")),signal(!strcmp(type,"signal")),dicom(!strcmp(type,"dicom")),editable(edit),dims(d),
        win(w,h),screen(*this,w-24,h-164),sheet(w-24,h-115),
        notes(12,h-47,110,32,"Annotations"),undo(w-364,h-47,72,32,"Undo"),
        redo(w-286,h-47,72,32,"Redo"),save(w-208,h-47,90,32,"Save"),close(w-112,h-47,100,32,"Close"),
        label(181,h-47,w-694,32,"Label"),frame(w-500,h-47,128,32,"Set frame note"),
        slider(12,h-96,w-24,26),yaw(w-186,9,168,19,"Yaw"),pitch(w-186,32,168,19,"Pitch"),
        status(12,h-69,w-24,19) {
        win.end();win.owner=this;win.color(::color(0xf2f6f8));
        title=std::string(edit?"EasyPath Annotator | ":"EasyPath Viewer | ")+fs::u8path(file).filename().u8string();
        win.copy_label(title.c_str());
        win.callback([](Fl_Widget*,void* v){((Workspace*)v)->finish();},this);
        status.align(FL_ALIGN_LEFT|FL_ALIGN_INSIDE|FL_ALIGN_CLIP);status.labelsize(13);
        for(auto* widget:std::vector<Fl_Widget*>{&back,&next,&play,&position,&span,&channel,&center,&width,&volume,
                    &notes,&undo,&redo,&save,&close,&frame,&slider,&yaw,&pitch}){
            widget->labelsize(13);
            widget->callback([](Fl_Widget* w,void* v){((Workspace*)v)->action(w);},this);
        }
        for(auto* w:{&yaw,&pitch,&slider}){w->type(FL_HOR_NICE_SLIDER);w->step(1);w->textsize(12);}
        for(auto* w:{&position,&span,&channel,&center,&width})w->when(FL_WHEN_RELEASE|FL_WHEN_ENTER_KEY);
        yaw.range(-180,180);pitch.range(-90,90);yaw.value(25);pitch.value(-12);
        yaw.hide();pitch.hide();
        save.color(::color(0x26765e));save.labelcolor(FL_WHITE);label.maximum_size(1024);
        if(!editable){for(auto* w:{&undo,&redo,&save,&frame})w->hide();label.hide();}
        if(!dicom){volume.hide();width.hide();center.hide();}
        if(!signal){span.hide();channel.hide();}
        if(table){
            for(auto* w:{&back,&next,&play,&notes,&frame})w->hide();
            label.hide();screen.hide();position.hide();slider.hide();
            auto lookup=[](Fl_Widget*,void* ptr){
                auto& v=*(Workspace*)ptr;
                Args p{double(v.found)};
                if(!*v.search.value()||!call("find",p,v.search.value()))return;
                v.found=int(p[0]);
                if(v.found<0){fl_message("No matching cells.");return;}
                int row=int(p[1]),col=int(p[2]);
                v.sheet.set_selection(row,col,row,col);
                v.sheet.row_position(row);v.sheet.col_position(col);v.sheet.redraw();
            };
            find.callback(lookup,this);search.callback(lookup,this);search.when(FL_WHEN_ENTER_KEY_ALWAYS);
            sheet.rows(int(d[0]));sheet.cols(int(d[1]));sheet.row_height_all(28);sheet.col_width_all(158);
            sheet.callback([](Fl_Widget*,void* ptr){
                auto* v=(Workspace*)ptr;
                auto& grid=v->sheet;
                if(grid.callback_context()!=Fl_Table::CONTEXT_CELL||Fl::event()!=FL_PUSH||!Fl::event_clicks())return;
                Args q{double(grid.callback_row()),double(grid.callback_col())};
                std::string value;
                if(call("cell",q,"",&value)&&edit_text("Cell",value,v->editable)&&call("edit",q,value.c_str()))v->refresh();
            },this);
            sheet.when(FL_WHEN_CHANGED|FL_WHEN_RELEASE);
        } else {
            sheet.hide();search.hide();find.hide();
            if(signal){
                frame.hide();play.hide();position.label("Start (s)");position.align(FL_ALIGN_LEFT);
                span.range(std::min(.001,d[0]),d[0]);span.value(std::min(10.,d[0]));
                channel.range(1,d[1]);channel.step(1);channel.value(1);slider.step(.0001);
                label.tooltip("Label a time interval by dragging across the waveform");
            }else{
                position.range(1,d[0]);position.step(1);slider.range(1,d[0]);
                position.value(dicom?std::floor(d[0]/2)+1:1);
                label.tooltip("Click a point on the frame, or use Set frame note");
                if(dicom){
                    center.range(-10000000,10000000);center.value(d[1]);width.range(.01,20000000);width.value(d[2]);
                    if(d[0]<=1)volume.deactivate();
                }
            }
        }
        refresh();
    }

    ~Workspace(){stop();win.owner=nullptr;}
    void stop(){Fl::remove_timeout(tick,this);playing=false;play.label("Play");}
    static void tick(void* v){
        auto& m=*(Workspace*)v;
        if(!m.playing)return;
        if(m.position.value()>=m.dims[0]){m.stop();return;}
        m.position.value(m.position.value()+1);
        m.refresh();
        if(m.playing)Fl::repeat_timeout(m.delay/1000.,tick,v);
    }
    void refresh(){
        bool mpr=volume.value()!=0;
        if(signal){
            span.value(std::clamp(span.value(),span.minimum(),dims[0]));
            double last=dims[0]-span.value();
            position.range(0,last);slider.range(0,last);
            channel.value(std::clamp(std::round(channel.value()),1.,dims[1]));
        }
        if(!table){
            position.value(std::clamp(signal?position.value():std::round(position.value()),position.minimum(),position.maximum()));
            slider.value(position.value());
            Args q{double(screen.w()),double(screen.h()),signal?position.value():position.value()-1,double(mpr),
                span.value(),channel.value()-1,center.value(),width.value(),yaw.value(),pitch.value()};
            auto& pixels=screen.pixels;
            pixels.resize(size_t(screen.w())*screen.h()*3);
            screen.ready=!invoke("render","",q.data(),pixels.data(),int(pixels.size()));
            if(!screen.ready){stop();fl_alert("%s",(char*)pixels.data());}
            else delay=dicom?130:int(std::clamp(q[10],12.,60000.));
            screen.redraw();
        } else sheet.redraw();
        Args p{};p[4]=position.value()-1;
        std::string text;
        if(!call("state",p,"",&text))return;
        dirty=p[0];if(dirty)save.activate();else save.deactivate();
        if(p[1])undo.activate();else undo.deactivate();
        if(p[2])redo.activate();else redo.deactivate();
        std::string state;
        if(table)state=std::to_string(int(dims[0]))+" rows, "+std::to_string(int(dims[1]))+" columns";
        else if(signal)state=std::to_string(dims[0])+" s  |  "+std::to_string(int(dims[1]))+" channels";
        else state="Frame "+std::to_string(int(position.value()))+" / "+std::to_string(int(dims[0]));
        state+="  |  "+std::to_string(int(p[3]))+(table?" edits":" annotations");
        if(dirty)state+="  |  Unsaved";
        if(!text.empty())state+="  |  "+text;
        status.copy_label(state.c_str());
    }

    void finish(){
        stop();
        if(dirty){
            int n=fl_choice("Save changes to the annotation sidecar?","Cancel","Save","Discard");
            if(n<=0)return;
            Args a{};
            if(n==1&&!call("save",a))return;
        }
        win.hide();
    }
    void list(){
        Args a{}; if(!call("state",a))return;
        Fl_Double_Window pane(660,404,"Annotations");
        Fl_Hold_Browser rows(12,12,636,324);
        rows.format_char(0);
        for(int i=0;i<int(a[3]);i++){
            Args q{double(i)};std::string s;
            if(call("note",q,"",&s))rows.add(s.c_str());
        }
        Fl_Button del(12,350,132,32,"Remove"),done(531,350,117,32,"Close");
        if(!editable)del.hide();
        del.callback([](Fl_Widget*,void* ptr){
            auto* rows=(Fl_Hold_Browser*)ptr;
            int i=rows->value();
            Args args{double(i-1)};
            if(i>0&&call("delete",args))rows->remove(i);
        },&rows);
        done.callback([](Fl_Widget* w,void*){w->window()->hide();});
        pane.end();modal(pane);
    }
    void action(Fl_Widget* w){
        bool running=playing;
        stop();
        Args a{};
        if(w==&close){finish();return;}
        if(w==&play){
            if(running)return;
            if(position.value()>=dims[0])position.value(1);
            playing=true;play.label("Pause");
            Fl::add_timeout(delay/1000.,tick,this);
        }
        if(w==&notes)list();
        if(w==&volume){
            if(volume.value()){yaw.show();pitch.show();}
            else {yaw.hide();pitch.hide();}
        }
        if(w==&back||w==&next)position.value(position.value()+(w==&back?-1:1)*(signal?span.value():1));
        if(w==&slider)position.value(slider.value());
        if(w==&undo)call("undo",a);
        if(w==&redo)call("redo",a);
        if(w==&save)call("save",a);
        if(w==&frame){
            a[0]=position.value()-1;
            call("frame",a,label.value());
        }
        refresh();
    }
};

int Panel::handle(int e){
    if(owner&&(e==FL_KEYDOWN||e==FL_SHORTCUT)){
        int key=Fl::event_key();
        if(owner->editable&&Fl::event_state(FL_CTRL|FL_META)){
            if(key=='s'){owner->action(&owner->save);return 1;}
            if((key=='z'||key=='y')&&Fl::focus()!=&owner->label&&Fl::focus()!=&owner->search){
                owner->action(key=='y'||Fl::event_state(FL_SHIFT)?&owner->redo:&owner->undo);return 1;
            }
        }
        if(!owner->table&&(key==FL_Page_Up||key==FL_Page_Down)){
            owner->action(key==FL_Page_Up?&owner->back:&owner->next);return 1;
        }
    }
    return Fl_Double_Window::handle(e);
}
void Screen::draw(){
    if(ready)fl_draw_image(pixels.data(),x(),y(),w(),h(),3);
    else {fl_color(FL_BLACK);fl_rectf(x(),y(),w(),h());}
    if(drag>=0){
        fl_color(::color(0xf9bc4d));fl_rect(x()+std::min(x0,drag),y(),std::abs(x0-drag)+1,h());
    }
}
int Screen::handle(int e){
    auto& m=owner;
    if(!ready||(!m.editable&&!m.volume.value()))return 0;
    int px=Fl::event_x()-x(),py=Fl::event_y()-y();
    if(e==FL_PUSH){m.stop();x0=px;y0=py;return 1;}
    if(e==FL_DRAG&&m.signal){drag=std::clamp(px,0,w());redraw();return 1;}
    if(e==FL_RELEASE){
        drag=-1;
        if(m.volume.value()&&x0>=w()/2&&y0>=h()/2){
            m.yaw.value(std::clamp(m.yaw.value()+px-x0,-180.,180.));
            m.pitch.value(std::clamp(m.pitch.value()+py-y0,-90.,90.));
        }else{
            Args p{double(x0),double(y0),m.signal?m.position.value():m.position.value()-1,
                    double(m.volume.value()),double(px),m.span.value()};
            if(call("click",p,m.label.value())&&m.volume.value())m.position.value(p[2]+1);
        }
        m.refresh();
        return 1;
    }
    return 0;
}

static bool open_data(const char* type,const char* path,bool edit,int sheet=0,bool test=false){
    Args args{double(sheet)};
    if(!call((std::string("open-")+type).c_str(),args,path,nullptr,test)){
        call("close",args);return false;
    }
    bool ok=true;
    {
        int width=std::clamp(Fl::w()-44,1020,1500),height=std::clamp(Fl::h()-95,540,940);
        Workspace view(type,path,args,edit,width,height);
        if(test){
            view.win.show();Fl::check();
            if(view.dicom){view.volume.value(1);view.action(&view.volume);}
            else if(!view.table)view.action(&view.next);
            ok=view.table||view.screen.ready;
            view.win.hide();
        }else modal(view.win);
    }
    call("close",args);
    return ok;
}

static bool choose(Fl_Widget* target,bool edit){
    static Fl_Menu_Item options[]={{"Whole-slide image..."},{"DICOM series..."},{"1D time series..."},
                                    {"1D table..."},{"Video or GIF..."},{nullptr}};
    auto* choice=options->pulldown(target->x(),target->y()+target->h(),180,0);
    if(!choice)return true;
    int k=int(choice-options);
    if(!k)return false;
    static const char* types[]={"","dicom","signal","table","movie"};
    static const char* filters[]={"","DICOM\t*.{dcm,dicom,ima,DCM,IMA}\nAll files\t*",
        "Signals\t*.{csv,tsv,edf,bdf,CSV,EDF,BDF}","Tables\t*.{csv,tsv,xlsx,CSV,XLSX}",
        "Video and GIF\t*.{gif,mp4,mov,avi,mkv,webm,m4v,mpg,mpeg,wmv,GIF,MP4}"};
    Fl_Native_File_Chooser f(Fl_Native_File_Chooser::BROWSE_FILE);
    f.title(k==1?"Choose one file from the DICOM series":choice->text);
    f.filter(filters[k]);
    if(f.show()==0&&f.filename()){
        int sheet=0;
        std::string ext=fs::u8path(f.filename()).extension().u8string();
        if(k==3&&(ext==".xlsx"||ext==".XLSX")){
            auto* n=fl_input("Worksheet number","1");
            if(!n)return true;
            sheet=std::atoi(n)-1;
            if(sheet<0){fl_alert("Choose a positive worksheet number.");return true;}
        }
        open_data(types[k],f.filename(),edit,sheet);
    }
    return true;
}
}
API void media_register(media::Call call){media::invoke=call;}
API int media_check(const char* type,const char* path,int edit){
    Fl::scheme("gtk+");
    return media::open_data(type,path,edit!=0,0,true)?0:1;
}
