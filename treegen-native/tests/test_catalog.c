/* Exercise the catalog through the same C interface as the samples. No JavaScript files needed. */
#include <treegen/treegen.h>

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static const char* species = "catalog";

#define CHECK(test) do { \
  if (!(test)) { \
    fprintf(stderr, "%s: %s failed: %s\n", species, #test, tg_last_error()); \
    exit(EXIT_FAILURE); \
  } \
} while (0)

static void checkFloats(const float* a, const float* b, size_t count) {
  CHECK(a && b && !memcmp(a, b, count * sizeof(float)));
  for (size_t i = 0; i < count; ++i) CHECK(isfinite(a[i]));
}

static void checkImage(tg_image a, tg_image b) {
  CHECK(a.texels && b.texels && a.width == 128 && a.height == 128);
  CHECK(a.width == b.width && a.height == b.height && a.levels == b.levels);
  size_t bytes = 0;
  for (uint32_t i = 0; i <= a.levels; ++i) {
    const uint32_t size = a.width >> i;
    CHECK(size);
    bytes += 4 * size * size;
  }
  CHECK(!memcmp(a.texels, b.texels, bytes));
}

static void checkPlant(tg_recipe* recipe) {
  tg_plant *first = NULL, *second = NULL;
  CHECK(tg_grow(recipe, &first) == TG_OK);
  CHECK(tg_grow(recipe, &second) == TG_OK);
  const uint32_t count = tg_plant_part_count(first);
  CHECK(count && count == tg_plant_part_count(second));
  for (uint32_t i = 0; i < count; ++i) {
    tg_part a = TG_INIT(tg_part), b = TG_INIT(tg_part);
    CHECK(tg_plant_part(first, i, &a) == TG_OK);
    CHECK(tg_plant_part(second, i, &b) == TG_OK);
    CHECK(a.is_leaf == b.is_leaf && a.vertex_count && a.vertex_count == b.vertex_count);
    CHECK(a.index_count && a.index_count % 3 == 0 && a.index_count == b.index_count);
    CHECK(!memcmp(a.indices, b.indices, a.index_count * sizeof(uint32_t)));
    for (uint32_t j = 0; j < a.index_count; ++j) CHECK(a.indices[j] < a.vertex_count);
    checkFloats(a.positions, b.positions, 3 * a.vertex_count);
    checkFloats(a.normals, b.normals, 3 * a.vertex_count);
    checkFloats(a.colours, b.colours, 3 * a.vertex_count);
    checkFloats(a.uvs, b.uvs, 2 * a.vertex_count);
    checkImage(a.colour, b.colour);
    checkImage(a.normal, b.normal);
    checkImage(a.orm, b.orm);
  }
  tg_plant_destroy(first);
  tg_plant_destroy(second);
}

int main(void) {
  const uint32_t count = tg_species_count();
  CHECK(count == 1837);
  CHECK(!tg_species_name(count) && !tg_species_kind(count));
  CHECK(!strcmp(tg_species_name(1457), "Fly Agaric"));
  CHECK(!strcmp(tg_species_name(1535), "Alpine Scree"));
  CHECK(!strcmp(tg_species_name(1536), "Fuji Cherry"));
  CHECK(!strcmp(tg_species_name(1538), "Early Crocus"));
  CHECK(!strcmp(tg_species_name(1737), "Bohemian Whitebeam"));
  CHECK(!strcmp(tg_species_kind(1536), "tree"));
  CHECK(!strcmp(tg_species_kind(1538), "flower"));
  CHECK(!strcmp(tg_species_kind(1541), "crop"));
  CHECK(!strcmp(tg_species_kind(1543), "shrub"));
  CHECK(!strcmp(tg_species_kind(1600), "grass"));
  tg_set_threads_per_plant(1);
  for (uint32_t i = 0; i < count; ++i) {
    const char* kind = tg_species_kind(i);
    CHECK(tg_species_name(i) && kind);
    species = tg_species_name(i);
    for (uint32_t j = 0; j < i; ++j) CHECK(strcmp(species, tg_species_name(j)));
    tg_recipe* recipe = NULL;
    CHECK(tg_recipe_create(species, &recipe) == TG_OK);
    if (i >= 1536 || !strcmp(species, "River Red Gum")) {
      CHECK(tg_recipe_set_number(recipe, "resolution", 128) == TG_OK);
      CHECK(tg_recipe_set_text(recipe, "detail", "balanced") == TG_OK);
      checkPlant(recipe);
      CHECK(tg_recipe_set_text(recipe, "detail", "closeup") == TG_OK);
      checkPlant(recipe);
      if (strcmp(kind, "tree") && strcmp(kind, "shrub")) {
        tg_plant* empty = NULL;
        CHECK(tg_recipe_set_number(recipe, "density", 0) == TG_OK);
        CHECK(tg_grow(recipe, &empty) == TG_OK);
        CHECK(!tg_plant_part_count(empty));
        tg_plant_destroy(empty);
      }
    }
    tg_recipe_destroy(recipe);
  }
  return EXIT_SUCCESS;
}
