// Local persistent Whisper worker; protocol validated by STT Stream Lab.
// stdin: "<pt|en> <audio_ctx> <n_samples>\n" + signed PCM16LE mono at 16 kHz.
// stdout: one JSON object per request. Native logs remain on stderr.
#include "whisper.h"
#include "ggml-backend.h"
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#include <windows.h>
#endif
#include <chrono>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>
#include <iomanip>
#include <cstdio>
#include <utility>

using Clock = std::chrono::steady_clock;
static double seconds(Clock::time_point start) {
    return std::chrono::duration<double>(Clock::now()-start).count();
}
static std::string quote(const std::string &s) {
    std::ostringstream o; o << '"';
    for (unsigned char c : s) {
        if (c=='"' || c=='\\') o << '\\' << char(c);
        else if (c < 32) o << "\\u00" << std::hex << std::setw(2) << std::setfill('0') << int(c) << std::dec;
        else o << char(c);
    }
    o << '"'; return o.str();
}
static int devices() {
    ggml_backend_load_all();
    // Device order matches Whisper's GPU ordinal (not the physical Vulkan index).
    int ordinal = 0;
    std::cout << "[";
    bool first = true;
    for (size_t i = 0; i < ggml_backend_dev_count(); ++i) {
        auto dev = ggml_backend_dev_get(i);
        auto type = ggml_backend_dev_type(dev);
        if (type != GGML_BACKEND_DEVICE_TYPE_GPU && type != GGML_BACKEND_DEVICE_TYPE_IGPU) continue;
        const std::string name = ggml_backend_dev_name(dev);
        if (name.rfind("Vulkan", 0) == 0) {
            size_t free = 0, total = 0;
            ggml_backend_dev_memory(dev, &free, &total);
            if (!first) std::cout << ",";
            first = false;
            std::cout << "{\"index\":" << ordinal << ",\"name\":" << quote(name)
                      << ",\"description\":" << quote(ggml_backend_dev_description(dev))
                      << ",\"discrete\":" << (type==GGML_BACKEND_DEVICE_TYPE_GPU ? "true" : "false")
                      << ",\"free\":" << free << ",\"total\":" << total << "}";
        }
        ++ordinal;
    }
    std::cout << "]" << std::endl;
    return 0;
}
static int run(int argc, char **argv) {
#ifdef _WIN32
    // The CRT must not translate PCM bytes or interpret Ctrl+Z as EOF.
    _setmode(_fileno(stdin), _O_BINARY);
    _setmode(_fileno(stdout), _O_BINARY);
#endif
    if (argc == 2 && std::string(argv[1]) == "--devices") return devices();
    if (argc != 4 && argc != 5) {
        std::cerr << "usage: stt-runner MODEL THREADS vulkan|cpu [gpu-ordinal]\n"; return 2;
    }
    int threads;
    try { threads=std::stoi(argv[2]); } catch (...) { return 2; }
    const std::string backend=argv[3];
    if (threads<1 || (backend!="vulkan" && backend!="cpu")) return 2;
    auto cp=whisper_context_default_params();
    cp.use_gpu=backend=="vulkan";
    cp.gpu_device=0; // legacy physical filter exposes logical index zero
    if (argc == 5) {
        try { cp.gpu_device=std::stoi(argv[4]); } catch (...) { return 2; }
        if (cp.gpu_device < 0) return 2;
    }
    auto start=Clock::now();
    auto *ctx=whisper_init_from_file_with_params(argv[1], cp);
    if (!ctx) { std::cerr << "model initialization failed\n"; return 3; }
    std::cout << "{\"event\":\"ready\",\"load_s\":" << seconds(start) << "}" << std::endl;
    std::string line;
    while (std::getline(std::cin,line)) {
        if (line=="quit") break;
        std::istringstream in(line);
        std::string lang; int ac=0,n=0;
        if (!(in>>lang>>ac>>n) || (lang!="pt" && lang!="en") || ac!=0 || n<1 || n>16000*600) {
            std::cerr << "invalid request\n"; break;
        }
        std::vector<unsigned char> raw(static_cast<size_t>(n)*2);
        if (!std::cin.read(reinterpret_cast<char*>(raw.data()),raw.size())) break;
        std::vector<float> pcm(n);
        for (int i=0;i<n;++i) {
            int x=int(raw[2*i]) | (int(raw[2*i+1])<<8);
            if (x>=32768) x-=65536;
            pcm[i]=float(x)/32768.0f;
        }
        auto p=whisper_full_default_params(WHISPER_SAMPLING_GREEDY);
        p.n_threads=threads;
        p.language=lang.c_str();
        p.translate=false;
        p.detect_language=false;
        p.no_context=true;
        p.print_progress=false;
        p.print_realtime=false;
        p.print_timestamps=false;
        p.print_special=false;
        p.audio_ctx=0; // full context: our benchmarks showed better WER
        p.greedy.best_of=1;
        p.beam_search.beam_size=1;
        auto t0=Clock::now();
        int rc=whisper_full(ctx,p,pcm.data(),n);
        double elapsed=seconds(t0);
        std::string text;
        if (rc==0) {
            int count=whisper_full_n_segments(ctx);
            for (int i=0;i<count;++i) {
                const char *seg=whisper_full_get_segment_text(ctx,i);
                if (seg) { if (!text.empty()) text+=' '; text+=seg; }
            }
        }
        std::cout << "{\"event\":\"result\",\"rc\":" << rc
                  << ",\"infer_s\":" << elapsed << ",\"text\":" << quote(text) << "}" << std::endl;
        if (rc!=0) break;
    }
    whisper_free(ctx);
    return 0;
}

#ifdef _MSC_VER
// Windows paths can contain accents or non-Latin characters. Whisper expects UTF-8.
int wmain(int argc, wchar_t **argv) {
    std::vector<std::string> args;
    std::vector<char *> ptr;
    for (int i=0;i<argc;++i) {
        int n=WideCharToMultiByte(CP_UTF8,0,argv[i],-1,nullptr,0,nullptr,nullptr);
        if (n<=0) return 2;
        std::string value(static_cast<size_t>(n), '\0');
        WideCharToMultiByte(CP_UTF8,0,argv[i],-1,value.data(),n,nullptr,nullptr);
        value.pop_back();
        args.push_back(std::move(value));
    }
    for (auto &arg : args) ptr.push_back(arg.data());
    return run(argc,ptr.data());
}
#else
int main(int argc, char **argv) { return run(argc,argv); }
#endif
