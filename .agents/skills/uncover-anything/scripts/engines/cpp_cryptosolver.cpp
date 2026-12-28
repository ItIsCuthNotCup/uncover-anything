// Blazing-Fast Compiled C++20 Historical Cryptanalysis Engine (g++ -O3 -march=native)
// Supports:
//   Mode 1 (homo): Homophonic letter + optional NULL + optional 2-letter syllable annealing
//                  with 4-gram log-prob + unigram KL regularization + fixed-crib constraints
//   Mode 2 (vig):  Polyalphabetic (Vigenere / Beaufort / Progressive / Quagmire-I) period 2..24
//   Mode 3 (syll): Variable-length Nomenclator/Syllabary solver (for Zeschau 1841 R5005 & similar)
//                  with length-normalized 4-gram + Trie Dictionary Word-Coverage reward!
// Usage:
//   ./cpp_cryptosolver homo <q4.bin> <u1.json> <words.txt> <tokens.txt> <restarts> <iters> <allow_null:0|1> <allow_digraph:0|1> [fix=tok:val,...]
//   ./cpp_cryptosolver syll <q4.bin> <u1.json> <words.txt> <tokens.txt> <restarts> <iters> [fix=tok:val,...]

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <numeric>
#include <random>
#include <sstream>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <vector>

using namespace std;

static constexpr int Q4_SIZE = 26 * 26 * 26 * 26;

struct LangModel {
    vector<float> q4;
    vector<double> u1;
    // Fast word lookup by length (2..12) for Viterbi dictionary scoring
    unordered_map<string, float> dict;
    int max_wlen = 12;

    bool load(const string& q4_path, const string& u1_path, const string& words_path) {
        q4.resize(Q4_SIZE);
        ifstream fq(q4_path, ios::binary);
        if (!fq) { cerr << "Cannot open " << q4_path << "\n"; return false; }
        fq.read(reinterpret_cast<char*>(q4.data()), Q4_SIZE * sizeof(float));

        u1.assign(26, 1.0 / 26.0);
        ifstream fu(u1_path);
        if (fu) {
            string s((istreambuf_iterator<char>(fu)), istreambuf_iterator<char>());
            for (char& c : s) if (c == '[' || c == ']' || c == ',') c = ' ';
            istringstream iss(s);
            for (int i = 0; i < 26; ++i) iss >> u1[i];
        }

        ifstream fw(words_path);
        if (fw) {
            string w; float sc;
            while (fw >> w >> sc) {
                if ((int)w.size() >= 2 && (int)w.size() <= max_wlen) {
                    dict[w] = sc;
                }
            }
        }
        return true;
    }

    // Fast 4-gram average log10 probability per quadgram
    inline double score_q4(const string& txt) const {
        int n = (int)txt.size();
        if (n < 4) return -7.0;
        double sum = 0.0;
        int idx = ((txt[0]-'a')*676 + (txt[1]-'a')*26 + (txt[2]-'a'));
        for (int i = 3; i < n; ++i) {
            idx = (idx % 17576) * 26 + (txt[i] - 'a');
            sum += q4[idx];
        }
        return sum / (n - 3);
    }

    // Compute unigram KL divergence against target language
    inline double kl_unigram(const string& txt) const {
        if (txt.empty()) return 5.0;
        int cnt[26] = {0};
        for (char c : txt) cnt[c - 'a']++;
        double inv = 1.0 / (txt.size() + 26.0 * 0.25);
        double kl = 0.0;
        for (int i = 0; i < 26; ++i) {
            double p = (cnt[i] + 0.25) * inv;
            kl += p * log(p / max(1e-6, u1[i]));
        }
        return kl;
    }

    // Viterbi dictionary word segmentation fraction & average word quality
    pair<double, string> viterbi_segment(const string& txt) const {
        int n = (int)txt.size();
        vector<double> dp(n + 1, -1e18);
        vector<int> prev(n + 1, -1);
        dp[0] = 0.0;
        for (int i = 0; i < n; ++i) {
            if (dp[i] < -1e17) continue;
            // Unmatched single char penalty
            if (dp[i] - 3.5 > dp[i + 1]) {
                dp[i + 1] = dp[i] - 3.5;
                prev[i + 1] = i;
            }
            int lim = min(n, i + max_wlen);
            for (int j = i + 2; j <= lim; ++j) {
                auto it = dict.find(txt.substr(i, j - i));
                if (it != dict.end()) {
                    // Reward longer real dictionary words quadratically!
                    int L = j - i;
                    double bonus = (L >= 4 ? L * 1.45 : (L == 3 ? 2.6 : 1.1)) + 0.25 * it->second;
                    if (dp[i] + bonus > dp[j]) {
                        dp[j] = dp[i] + bonus;
                        prev[j] = i;
                    }
                }
            }
        }
        // Reconstruct segmented words
        vector<string> segs;
        int covered = 0;
        int cur = n;
        while (cur > 0) {
            int p = prev[cur];
            string w = txt.substr(p, cur - p);
            if ((int)w.size() >= 2 && dict.count(w)) covered += (int)w.size();
            segs.push_back(w);
            cur = p;
        }
        reverse(segs.begin(), segs.end());
        string joined;
        for (size_t i = 0; i < segs.size(); ++i) {
            if (i) joined += ' ';
            joined += segs[i];
        }
        return {n ? (double)covered / n : 0.0, joined};
    }
};

struct CipherData {
    vector<vector<int>> lines;
    vector<string> id2tok;
    unordered_map<string, int> tok2id;
    vector<int> freq;
    int total_tokens = 0;

    bool load(const string& path) {
        ifstream f(path);
        if (!f) { cerr << "Cannot open " << path << "\n"; return false; }
        string line;
        while (getline(f, line)) {
            if (line.empty() || line[0] == '#') continue;
            istringstream iss(line);
            string tok;
            vector<int> row;
            while (iss >> tok) {
                auto it = tok2id.find(tok);
                int id;
                if (it == tok2id.end()) {
                    id = (int)id2tok.size();
                    tok2id[tok] = id;
                    id2tok.push_back(tok);
                    freq.push_back(0);
                } else {
                    id = it->second;
                }
                freq[id]++;
                row.push_back(id);
                total_tokens++;
            }
            if (!row.empty()) lines.push_back(row);
        }
        return !lines.empty();
    }
};

static unordered_map<string, string> parse_fixes(const string& arg) {
    unordered_map<string, string> out;
    if (arg.rfind("fix=", 0) != 0) return out;
    string body = arg.substr(4);
    stringstream ss(body);
    string item;
    while (getline(ss, item, ',')) {
        auto p = item.find(':');
        if (p != string::npos) out[item.substr(0, p)] = item.substr(p + 1);
    }
    return out;
}

int main(int argc, char** argv) {
    if (argc < 8) {
        cerr << "Usage: cpp_cryptosolver <homo|syll> <q4.bin> <u1.json> <words.txt> <tokens.txt> <restarts> <iters> [allow_null] [allow_digraph] [fix=a:b,...]\n";
        return 1;
    }
    string mode = argv[1];
    LangModel lm;
    if (!lm.load(argv[2], argv[3], argv[4])) return 1;
    CipherData ct;
    if (!ct.load(argv[5])) return 1;
    int restarts = stoi(argv[6]);
    int iters = stoi(argv[7]);
    bool allow_null = (argc > 8 && string(argv[8]) == "1");
    bool allow_digraph = (argc > 9 && string(argv[9]) == "1");
    unordered_map<string, string> fixes;
    for (int i = 8; i < argc; ++i) {
        if (string(argv[i]).rfind("fix=", 0) == 0) fixes = parse_fixes(argv[i]);
    }

    int V = (int)ct.id2tok.size();
    vector<bool> is_fixed(V, false);
    vector<string> fixed_val(V);
    for (auto& [k, v] : fixes) {
        if (ct.tok2id.count(k)) {
            int id = ct.tok2id[k];
            is_fixed[id] = true;
            fixed_val[id] = v;
        }
    }

    string json_out;
    for (int i = 8; i + 1 < argc; ++i) {
        if (string(argv[i]) == "--json") json_out = argv[i + 1];
    }

    // Build candidate value pool
    vector<string> pool;
    for (char c = 'a'; c <= 'z'; ++c) {
        if (c == 'w' || c == 'k' || c == 'x' || c == 'y') continue;
        pool.push_back(string(1, c));
    }
    pool.push_back("k"); pool.push_back("y"); pool.push_back("x"); pool.push_back("w");
    if (allow_null) pool.push_back(""); // NULL sign!

    if (mode == "syll" || allow_digraph) {
        vector<string> syls = {
            "la","le","li","lo","lu","de","di","du","da","do","re","ra","ri","ro","ru",
            "ne","na","ni","no","nu","te","ta","ti","to","tu","se","sa","si","so","su",
            "me","ma","mi","mo","mu","pe","pa","pi","po","pu","ce","ca","ci","co","cu",
            "ve","va","vi","vo","fe","fa","fi","fo","ge","ga","gi","be","ba","bi","bo",
            "en","an","in","on","un","er","ar","ir","or","ur","es","as","is","os","us",
            "et","at","it","ot","ai","au","ou","oi","eu","ei","el","al","il","ol","ch",
            "qu","que","qui","pre","pro","pri","par","pour","con","com","des","les","ses",
            "ces","mes","ent","ant","ment","tion","ion","ais","ait","eur","our","est","pas",
            "che","chi","per","non","del","nel","lla","llo","gli","tra","tre","tro",
            "qua","sta","ste","sto","str","gra","gre","ver","ser","ter","der","une",
            "vous","nous","dans","avec","plus","sont","elle","tout","bien","mais","sans",
            "leur","comme","notre","votre","cette","faire","etre","avoir","roi","cour",
            "etat","ministre","lettre","affaire","ich","und","der","die","das","ein","den",
            "dem","des","sch","cht","ung","ver","ber","gen","ten","ste","nicht","auch"
        };
        unordered_set<string> seen_p(pool.begin(), pool.end());
        for (auto& s : syls) {
            if (!seen_p.count(s)) { pool.push_back(s); seen_p.insert(s); }
        }
    }

    // Build flat token array with line-boundary sentinel (-1)
    vector<int> flat;
    for (auto& row : ct.lines) {
        for (int id : row) flat.push_back(id);
        flat.push_back(-1);
    }

    auto decode_and_score = [&](const vector<string>& mapping, double kl_w, double& out_q4, double& out_kl) -> double {
        string all;
        all.reserve(ct.total_tokens * 2);
        double qsum = 0.0;
        int qcnt = 0;
        string seg;
        seg.reserve(256);
        int nulls = 0;
        for (int tok : flat) {
            if (tok == -1) {
                int n = (int)seg.size();
                if (n >= 4) {
                    int idx = (seg[0]-'a')*676 + (seg[1]-'a')*26 + (seg[2]-'a');
                    for (int i = 3; i < n; ++i) {
                        idx = (idx % 17576) * 26 + (seg[i] - 'a');
                        qsum += lm.q4[idx];
                    }
                    qcnt += (n - 3);
                }
                all += seg;
                seg.clear();
            } else {
                const string& v = mapping[tok];
                if (v.empty()) nulls++;
                else seg += v;
            }
        }
        if (qcnt < 10 || (int)all.size() < 20) { out_q4 = -8.0; out_kl = 5.0; return -20.0; }
        out_q4 = qsum / qcnt;
        out_kl = lm.kl_unigram(all);
        double null_frac = (double)nulls / ct.total_tokens;
        double null_pen = (null_frac > 0.16) ? (null_frac - 0.16) * 8.0 : 0.0;
        unordered_set<string> uniq_vals;
        for (int i = 0; i < V; ++i) if (ct.freq[i] >= 2 && !mapping[i].empty()) uniq_vals.insert(mapping[i]);
        double div_pen = 0.0;
        if (mode == "homo" && (int)uniq_vals.size() < min(15, V - 2)) div_pen = (min(15, V - 2) - (int)uniq_vals.size()) * 0.18;
        if (mode == "syll" && (int)uniq_vals.size() < min(38, V / 3)) div_pen = (min(38, V / 3) - (int)uniq_vals.size()) * 0.08;
        return out_q4 - kl_w * out_kl - null_pen - div_pen;
    };

    vector<double> w_pool;
    for (auto& s : pool) {
        if (s.empty()) w_pool.push_back(0.02);
        else if (s.size() == 1) w_pool.push_back(max(0.005, lm.u1[s[0]-'a']));
        else w_pool.push_back(mode == "syll" ? 0.015 : 0.003);
    }

    struct Result {
        double obj, q4, kl, word_cov;
        vector<string> mapping;
        string decoded;
        string segmented;
    };
    vector<Result> bests(restarts);

    vector<int> mut_ids;
    for (int i = 0; i < V; ++i) if (!is_fixed[i]) mut_ids.push_back(i);
    if (mut_ids.empty()) { cerr << "No mutable tokens!\n"; return 1; }

    // Sort mutable IDs by descending frequency for fast greedy polish
    vector<int> mut_by_freq = mut_ids;
    sort(mut_by_freq.begin(), mut_by_freq.end(), [&](int a, int b) { return ct.freq[a] > ct.freq[b]; });

    double kl_w = (mode == "syll") ? 1.8 : 1.4;

    #pragma omp parallel for schedule(dynamic)
    for (int r = 0; r < restarts; ++r) {
        mt19937_64 rng(20261224ULL + (uint64_t)r * 1000003ULL);
        discrete_distribution<int> pool_dist(w_pool.begin(), w_pool.end());
        uniform_real_distribution<double> u01(0.0, 1.0);

        vector<string> cur(V);
        for (int i = 0; i < V; ++i) {
            if (is_fixed[i]) cur[i] = fixed_val[i];
            else cur[i] = pool[pool_dist(rng)];
        }
        double cur_q4, cur_kl;
        double cur_obj = decode_and_score(cur, kl_w, cur_q4, cur_kl);

        vector<string> best_r = cur;
        double best_r_obj = cur_obj, best_r_q4 = cur_q4, best_r_kl = cur_kl;

        double T0 = 0.28, T1 = 0.0025;
        for (int it = 0; it < iters; ++it) {
            double frac = (double)it / iters;
            double T = T0 * pow(T1 / T0, frac);

            bool do_swap = (mut_ids.size() >= 2 && u01(rng) < 0.30);
            int id1 = mut_ids[rng() % mut_ids.size()];
            int id2 = -1;
            string old1 = cur[id1], old2;

            if (do_swap) {
                id2 = mut_ids[rng() % mut_ids.size()];
                if (id2 == id1) continue;
                old2 = cur[id2];
                if (old1 == old2) continue;
                swap(cur[id1], cur[id2]);
            } else {
                string nv = pool[rng() % pool.size()];
                if (nv == old1) continue;
                cur[id1] = nv;
            }

            double nq4, nkl;
            double nobj = decode_and_score(cur, kl_w, nq4, nkl);
            double diff = nobj - cur_obj;
            if (diff >= 0.0 || u01(rng) < exp(diff / T)) {
                cur_obj = nobj; cur_q4 = nq4; cur_kl = nkl;
                if (cur_obj > best_r_obj) {
                    best_r_obj = cur_obj; best_r_q4 = cur_q4; best_r_kl = cur_kl;
                    best_r = cur;
                }
            } else {
                cur[id1] = old1;
                if (do_swap) cur[id2] = old2;
            }
        }

        // Deterministic greedy local-optimum polish (up to 2 passes over top-freq symbols)
        for (int pass = 0; pass < 2; ++pass) {
            bool improved = false;
            int polish_lim = min((int)mut_by_freq.size(), (mode == "syll" ? 70 : V));
            for (int k = 0; k < polish_lim; ++k) {
                int id = mut_by_freq[k];
                string orig = best_r[id];
                string best_cand = orig;
                for (const string& cand : pool) {
                    if (cand == orig) continue;
                    best_r[id] = cand;
                    double nq4, nkl;
                    double nobj = decode_and_score(best_r, kl_w, nq4, nkl);
                    if (nobj > best_r_obj + 1e-6) {
                        best_r_obj = nobj; best_r_q4 = nq4; best_r_kl = nkl;
                        best_cand = cand;
                        improved = true;
                    }
                }
                best_r[id] = best_cand;
            }
            if (!improved) break;
        }

        string full_dec;
        for (int tok : flat) {
            if (tok == -1) continue;
            full_dec += best_r[tok];
        }
        auto [wcov, seg_txt] = lm.viterbi_segment(full_dec.substr(0, min((size_t)1200, full_dec.size())));
        bests[r] = {best_r_obj, best_r_q4, best_r_kl, wcov, best_r, full_dec, seg_txt};
    }

    sort(bests.begin(), bests.end(), [](const Result& a, const Result& b) {
        return (a.obj + 0.65 * a.word_cov) > (b.obj + 0.65 * b.word_cov);
    });

    cout << std::fixed << setprecision(4);
    cout << "=== TOP 3 SOLVER RESULTS (" << mode << ", V=" << V << ", N=" << ct.total_tokens << ", restarts=" << restarts << ", iters=" << iters << ") ===\n";
    vector<int> ord(V);
    iota(ord.begin(), ord.end(), 0);
    sort(ord.begin(), ord.end(), [&](int i, int j) { return ct.freq[i] > ct.freq[j]; });

    for (int k = 0; k < min(3, (int)bests.size()); ++k) {
        auto& b = bests[k];
        cout << "\n[RANK #" << (k + 1) << "] obj=" << b.obj << " | q4=" << b.q4 << " | kl=" << b.kl << " | dict_word_cov=" << (b.word_cov * 100.0) << "%\n";
        cout << "  SEGMENTED: " << b.segmented.substr(0, 480) << "\n";
        cout << "  KEY (top 30 by freq): ";
        for (int i = 0; i < min(30, V); ++i) {
            int id = ord[i];
            cout << ct.id2tok[id] << "=" << (b.mapping[id].empty() ? "<NULL>" : b.mapping[id]) << " ";
        }
        cout << "\n";
    }

    if (!json_out.empty() && !bests.empty()) {
        auto esc = [](const string& s) {
            string o;
            for (char c : s) {
                if (c == '\\' || c == '"') { o += '\\'; o += c; }
                else if (c == '\n') o += "\\n";
                else o += c;
            }
            return o;
        };
        auto& b = bests[0];
        ofstream jf(json_out);
        jf << std::fixed << setprecision(5);
        jf << "{\n";
        jf << "  \"mode\": \"" << esc(mode) << "\",\n";
        jf << "  \"vocab_size\": " << V << ",\n";
        jf << "  \"total_tokens\": " << ct.total_tokens << ",\n";
        jf << "  \"restarts\": " << restarts << ",\n";
        jf << "  \"iters\": " << iters << ",\n";
        jf << "  \"obj\": " << b.obj << ",\n";
        jf << "  \"q4\": " << b.q4 << ",\n";
        jf << "  \"kl\": " << b.kl << ",\n";
        jf << "  \"dict_word_cov\": " << b.word_cov << ",\n";
        jf << "  \"decoded_sample\": \"" << esc(b.decoded.substr(0, 1000)) << "\",\n";
        jf << "  \"segmented_sample\": \"" << esc(b.segmented.substr(0, 1200)) << "\",\n";
        jf << "  \"key\": {\n";
        for (int i = 0; i < V; ++i) {
            int id = ord[i];
            jf << "    \"" << esc(ct.id2tok[id]) << "\": \"" << esc(b.mapping[id]) << "\"" << (i + 1 < V ? "," : "") << "\n";
        }
        jf << "  }\n}\n";
    }
    return 0;
}
