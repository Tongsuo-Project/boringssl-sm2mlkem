// Test-only in-process TLS 1.3 handshake benchmark. No secret data is logged.
#include <atomic>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <thread>
#include <vector>
#include <openssl/bio.h>
#include <openssl/err.h>
#include <openssl/ssl.h>
#include <openssl/x509.h>

namespace {
using bssl::UniquePtr;
using Clock = std::chrono::steady_clock;
struct Group { const char *name; uint16_t id; };
constexpr Group groups[] = {
    {"X25519", SSL_GROUP_X25519},
    {"P-256", SSL_GROUP_SECP256R1},
    {"X25519MLKEM768", SSL_GROUP_X25519_MLKEM768},
    {"curveSM2MLKEM768", SSL_GROUP_CURVESM2_MLKEM768},
};

struct Sizes {
  size_t ch_count = 0, sh_count = 0;
  size_t ch_first = 0, ch_total = 0;
  size_t sh_final = 0, sh_total = 0;
};

// Count complete handshake messages (including their four-byte TLS handshake
// headers), not record headers, ciphertext overhead, TCP packets or certificates.
void Message(int write, int, int type, const void* buf, size_t len, SSL*,
             void* arg) {
  if (type != SSL3_RT_HANDSHAKE || len < 4 || !arg) {
    return;
  }
  auto& sizes = *static_cast<Sizes*>(arg);
  auto bytes = static_cast<const uint8_t*>(buf);
  if (!write && bytes[0] == SSL3_MT_CLIENT_HELLO) {
    if (!sizes.ch_count++) sizes.ch_first = len;
    sizes.ch_total += len;
  } else if (write && bytes[0] == SSL3_MT_SERVER_HELLO) {
    ++sizes.sh_count;
    sizes.sh_final = len;
    sizes.sh_total += len;
  }
}

bool Step(SSL* ssl, bool& complete) {
  if (complete) return true;
  int ret = SSL_do_handshake(ssl);
  if (ret == 1) {
    complete = true;
    return true;
  }
  int err = SSL_get_error(ssl, ret);
  return err == SSL_ERROR_WANT_READ || err == SSL_ERROR_WANT_WRITE;
}

bool Sample(SSL_CTX* client_ctx, SSL_CTX* server_ctx, const Group& group,
            size_t round, bool forced_hrr, bool write,
            bool wrong_hostname = false) {
  // Declare Sizes before SSL objects so the message callback's argument always
  // outlives them. The timed interval excludes SSL and BIO construction.
  Sizes sizes;
  UniquePtr<SSL> client(SSL_new(client_ctx)), server(SSL_new(server_ctx));
  if (!client || !server ||
      !SSL_set1_group_ids(client.get(), &group.id, 1) ||
      !SSL_set1_group_ids(server.get(), &group.id, 1) ||
      !SSL_set1_host(client.get(), wrong_hostname ? "wrong.example" : "bench.example") ||
      !SSL_set_tlsext_host_name(client.get(), "bench.example") ||
      (forced_hrr && !SSL_set1_client_key_shares(client.get(), nullptr, 0))) {
    return false;
  }

  SSL_set_connect_state(client.get());
  SSL_set_accept_state(server.get());
  SSL_set_msg_callback(server.get(), Message);
  SSL_set_msg_callback_arg(server.get(), &sizes);

  BIO *bio1, *bio2;
  if (!BIO_new_bio_pair(&bio1, 65536, &bio2, 65536)) return false;
  SSL_set_bio(client.get(), bio1, bio1);
  SSL_set_bio(server.get(), bio2, bio2);
  bool client_done = false, server_done = false;
  auto start = Clock::now();
  for (size_t i=0; i<1000 && !(client_done && server_done); i++) {
    if (!Step(client.get(), client_done) || !Step(server.get(), server_done)) {
      // A deliberately wrong host must fail certificate verification.
      if (wrong_hostname &&
          SSL_get_verify_result(client.get()) == X509_V_ERR_HOSTNAME_MISMATCH) {
        ERR_clear_error();
        return true;
      }
      return false;
    }
  }
  auto end = Clock::now();
  const bool hrr = SSL_used_hello_retry_request(client.get());
  if (wrong_hostname || !client_done || !server_done ||
      SSL_get_verify_result(client.get()) != X509_V_OK ||
      SSL_version(client.get()) != TLS1_3_VERSION ||
      SSL_version(server.get()) != TLS1_3_VERSION ||
      SSL_get_group_id(client.get()) != group.id ||
      SSL_get_group_id(server.get()) != group.id ||
      SSL_session_reused(client.get()) || SSL_session_reused(server.get()) ||
      SSL_CIPHER_get_protocol_id(SSL_get_current_cipher(client.get())) !=
          SSL_CIPHER_AES_128_GCM_SHA256 ||
      hrr != forced_hrr || hrr != static_cast<bool>(SSL_used_hello_retry_request(server.get())) ||
      sizes.ch_count != (hrr ? 2u : 1u) ||
      sizes.sh_count != (hrr ? 2u : 1u)) {
    return false;
  }
  if (write) {
    auto ns = std::chrono::duration_cast<std::chrono::nanoseconds>(end-start).count();
    std::printf("%zu,%s,%s,%lld,%d,%zu,%zu,%zu,%zu\n", round, group.name,
                forced_hrr ? "forced-HRR" : "initial-share",
                static_cast<long long>(ns), hrr, sizes.ch_first,
                sizes.ch_total, sizes.sh_final, sizes.sh_total);
  }
  return true;
}

bool Configure(SSL_CTX* ctx) {
  uint16_t cipher = SSL_CIPHER_AES_128_GCM_SHA256;
  SSL_CTX_set_session_cache_mode(ctx, SSL_SESS_CACHE_OFF);
  SSL_CTX_set_early_data_enabled(ctx, 0);
  return SSL_CTX_set_min_proto_version(ctx, TLS1_3_VERSION) &&
         SSL_CTX_set_max_proto_version(ctx, TLS1_3_VERSION) &&
         SSL_CTX_set1_tls13_ciphers(ctx, &cipher, nullptr, 1);
}
}  // namespace

int main(int argc, char** argv) {
  if (argc != 6) {
    std::fprintf(stderr, "Usage: %s CA.pem leaf.pem leaf.key SAMPLES FORCED_HRR_SAMPLES\n", argv[0]);
    return 2;
  }
  size_t samples = std::strtoull(argv[4], nullptr, 10);
  size_t retry_samples = std::strtoull(argv[5], nullptr, 10);
  if (samples < 1 || samples>100000 || retry_samples>100000) return 2;
  UniquePtr<SSL_CTX> client(SSL_CTX_new(TLS_method()));
  UniquePtr<SSL_CTX> server(SSL_CTX_new(TLS_method()));
  if (!client || !server || !Configure(client.get()) || !Configure(server.get()) ||
      !SSL_CTX_set_num_tickets(server.get(), 0) ||
      !SSL_CTX_load_verify_locations(client.get(), argv[1], nullptr) ||
      !SSL_CTX_use_certificate_chain_file(server.get(), argv[2]) ||
      !SSL_CTX_use_PrivateKey_file(server.get(), argv[3], SSL_FILETYPE_PEM) ||
      !SSL_CTX_check_private_key(server.get())) {
    ERR_print_errors_fp(stderr);
    return 1;
  }
  SSL_CTX_set_verify(client.get(), SSL_VERIFY_PEER, nullptr);
  if (!Sample(client.get(), server.get(), groups[1], 0, false, false, true)) {
    std::fprintf(stderr,"Negative hostname-verification check failed\n");
    ERR_print_errors_fp(stderr);
    return 1;
  }
  std::fprintf(stderr,"Negative hostname-verification check passed\n");
  std::puts("sample,group,scenario,handshake_ns,hrr,client_hello_first_bytes,client_hello_total_bytes,server_hello_final_bytes,server_hello_total_bytes");
  const size_t group_count=sizeof(groups)/sizeof(groups[0]);
  for (bool retry : {false, true}) {
    constexpr size_t warmup = 10;
    const size_t n = retry ? retry_samples : samples;
    if (!n) continue;
    for (size_t i=0; i<n+warmup; i++) {
      for (size_t j=0; j<group_count; j++) {
        auto& group=groups[(i+j)%group_count];
        if (!Sample(client.get(),server.get(),group,i>=warmup?i-warmup:0,
                    retry, i>=warmup)) {
          std::fprintf(stderr,"Handshake check failed: %s, round %zu, HRR %d\n",
                       group.name,i,retry);
          ERR_print_errors_fp(stderr);
          return 1;
        }
      }
    }
  }
  // Smoke test only; not timed. SSL_CTX objects are immutable and shared;
  // each thread creates independent SSL objects and paired BIOs per handshake.
  std::atomic<unsigned> successes{0};
  std::vector<std::thread> threads;
  constexpr unsigned kThreads=4, kPerThread=32;
  for (unsigned i=0; i<kThreads; i++) {
    threads.emplace_back([&] {
      for (unsigned j=0; j<kPerThread; j++) {
        if (Sample(client.get(), server.get(), groups[3], j, false, false)) {
          ++successes;
        }
      }
    });
  }
  for (auto& thread : threads) thread.join();
  std::fprintf(stderr, "Concurrent 4590 handshake smoke: %u/%u passed (see build flags for instrumentation)\n",
               successes.load(), kThreads*kPerThread);
  return successes.load()==kThreads*kPerThread ? 0 : 1;
}
