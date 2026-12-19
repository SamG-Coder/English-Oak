// Check the noise used to paint bark and leaves against individual samples, as in noise.js.
#include <cstdio>

#include "maths.hpp"

using treegen::Noise;

int main() {
  const Noise noise(149);
  // Include the seams, more grid lines than texels, and bands starting partway through a cell.
  constexpr Noise::Period periods[] = {{1, 1}, {5, 3}, {133, 119}, {151, 167}, {255, 255}};
  for (const auto period : periods)
    for (const int n : {128, 512, 2048}) {
      Noise::Rows rows(noise, n, period);
      const auto check = [&](int y) {
        rows.setRow(y);
        for (int x = 0; x < n; x++) {
          const double u = (x + 0.5) / n, v = (y + 0.5) / n;
          if (rows[x] != noise.noise(u, v, period)) {
            std::fprintf(stderr, "Noise differs at (%d, %d) in %d with period %d x %d\n", x, y, n, period.w, period.h);
            return false;
          }
        }
        return true;
      };
      for (int y = n / 3; y < n; y++)
        if (!check(y)) return 1;
      for (int y = 0; y < n / 3; y++)
        if (!check(y)) return 1;
    }

  // The grain can bend past either edge, and some patterns repeat several times across the picture.
  for (int i = -48; i <= 48; i++) {
    const double u = i / 16.0, v = -u / 2;
    if (noise.noise(u, v, 13, 7) != noise.noise(u - std::floor(u), v - std::floor(v), 13, 7)) {
      std::fprintf(stderr, "Noise did not repeat at (%g, %g)\n", u, v);
      return 1;
    }
  }
}
