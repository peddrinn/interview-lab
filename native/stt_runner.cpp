// Local persistent Whisper worker; protocol validated by STT Stream Lab.
// stdin: "<pt|en> <audio_ctx> <n_samples>\n" + signed PCM16LE mono at 16 kHz.
// stdout: one JSON object per request. Native logs remain on stderr.
#include "whisper.h"
#include <chrono>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>
#include <iomanip>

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
int main(int argc, char **argv) {
    if (argc != 4) {
        std::cerr << "usage: stt-runner MODEL THREADS vulkan|cpu\n"; return 2;
    }
    int threads;
    try { threads=std::stoi(argv[2]); } catch (...) { return 2; }
    const std::string backend=argv[3];
    if (threads<1 || (backend!="vulkan" && backend!="cpu")) return 2;
    auto cp=whisper_context_default_params();
    cp.use_gpu=backend=="vulkan";
    cp.gpu_device=0; // logical index after GGML_VK_VISIBLE_DEVICES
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
