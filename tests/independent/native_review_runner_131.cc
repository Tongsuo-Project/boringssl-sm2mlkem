// Independent test-only adapter for the Chromium 131 EC_METHOD layout.
// The corpus, input/output encoding and checks stay identical to the
// main/Stable runner. These macros dispatch through the legacy method
// function pointers rather than reimplementing the field functions.
#define ec_felem_mul(group, out, a, b) ((group)->meth->felem_mul((group), (out), (a), (b)))
#define ec_felem_sqr(group, out, a) ((group)->meth->felem_sqr((group), (out), (a)))
#include "native_review_runner.cc"
