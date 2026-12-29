// Test-only TLS-over-loopback client/server. Links BoringSSL, not OpenSSL.
#include <openssl/err.h>
#include <openssl/ssl.h>
#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>

static constexpr uint16_t kGroup = 4590;
static int Fail(const char *reason) {
  std::fprintf(stderr, "FAIL: %s\n", reason); ERR_print_errors_fp(stderr); return 1;
}
int main(int argc, char **argv) {
  if (argc != 5) {std::fprintf(stderr,"usage: %s client|server PORT CERT KEY\n",argv[0]); return 2;}
  const bool server = std::strcmp(argv[1],"server")==0;
  if (!server && std::strcmp(argv[1],"client")!=0) return 2;
  const int port=std::atoi(argv[2]); if (port<1 || port>65535) return 2;
  bssl::UniquePtr<SSL_CTX> ctx(SSL_CTX_new(TLS_method()));
  if (!ctx || !SSL_CTX_set_min_proto_version(ctx.get(), TLS1_3_VERSION) ||
      !SSL_CTX_set_max_proto_version(ctx.get(), TLS1_3_VERSION) ||
      !SSL_CTX_set1_group_ids(ctx.get(), &kGroup, 1)) return Fail("TLS configuration");
  if (server) {
    if (!SSL_CTX_use_certificate_chain_file(ctx.get(),argv[3]) ||
        !SSL_CTX_use_PrivateKey_file(ctx.get(),argv[4],SSL_FILETYPE_PEM) ||
        !SSL_CTX_check_private_key(ctx.get())) return Fail("server certificate");
  } else {
    if (!SSL_CTX_load_verify_locations(ctx.get(),argv[3],nullptr)) return Fail("test trust root");
    SSL_CTX_set_verify(ctx.get(),SSL_VERIFY_PEER,nullptr);
  }
  int fd=socket(AF_INET,SOCK_STREAM,0); if(fd<0) return Fail("socket");
  sockaddr_in addr={}; addr.sin_family=AF_INET; addr.sin_port=htons(port);
  addr.sin_addr.s_addr=htonl(INADDR_LOOPBACK);
  if (server) {
    int one=1; setsockopt(fd,SOL_SOCKET,SO_REUSEADDR,&one,sizeof(one));
    if(bind(fd,reinterpret_cast<sockaddr*>(&addr),sizeof(addr))<0 || listen(fd,1)<0) return Fail("listen");
    std::puts("READY"); std::fflush(stdout);
    int accepted=accept(fd,nullptr,nullptr); close(fd); fd=accepted;
    if(fd<0) return Fail("accept");
  } else if(connect(fd,reinterpret_cast<sockaddr*>(&addr),sizeof(addr))<0) return Fail("connect");
  bssl::UniquePtr<SSL> ssl(SSL_new(ctx.get()));
  if (!ssl || !SSL_set_fd(ssl.get(),fd)) return Fail("SSL_set_fd");
  if (!server && (!SSL_set_tlsext_host_name(ssl.get(),"localhost") || !SSL_set1_host(ssl.get(),"localhost"))) return Fail("hostname");
  if ((server?SSL_accept(ssl.get()):SSL_connect(ssl.get())) != 1) return Fail("handshake");
  const uint16_t negotiated=SSL_get_group_id(ssl.get());
  std::printf("NEGOTIATED_GROUP=%u NAME=%s VERSION=%04x RESUMED=%d\n",negotiated,
              SSL_get_group_name(negotiated),SSL_version(ssl.get()),SSL_session_reused(ssl.get()));
  std::fflush(stdout);
  if(negotiated!=kGroup || SSL_version(ssl.get())!=TLS1_3_VERSION || SSL_session_reused(ssl.get())) return Fail("unexpected negotiation");
  char buf[4096]={};
  if(server) {
    int n=SSL_read(ssl.get(),buf,sizeof(buf)-1); if(n<4 || std::memcmp(buf,"GET ",4)!=0) return Fail("HTTP request");
    const char reply[]="HTTP/1.0 200 OK\r\nContent-Length: 2\r\nConnection: close\r\n\r\nOK";
    if(SSL_write(ssl.get(),reply,sizeof(reply)-1)!=sizeof(reply)-1) return Fail("HTTP write");
  } else {
    const char req[]="GET / HTTP/1.0\r\nHost: localhost\r\n\r\n";
    if(SSL_write(ssl.get(),req,sizeof(req)-1)!=sizeof(req)-1) return Fail("HTTP write");
    int n=SSL_read(ssl.get(),buf,sizeof(buf)-1); if(n<12 || std::memcmp(buf,"HTTP/1.",7)!=0 || !std::strstr(buf," 200 ")) return Fail("HTTP response");
  }
  std::puts("HTTP_OK"); std::fflush(stdout);
  SSL_shutdown(ssl.get()); ssl.reset(); close(fd); return 0;
}
