/* Writes the PBR maps of a plant, a soil or the sea as .tga pictures, to look at them.
 *
 *   pbr_maps "Coconut Palm" [folder]     every part of the plant
 *   pbr_maps soil:sand [folder]
 *   pbr_maps water [folder]
 */
#include <stdio.h>
#include <string.h>
#include <treegen/pbr.h>

static void writeTga(const char* path, const uint8_t* rgba, uint32_t width, uint32_t height) {
  FILE* file = fopen(path, "wb");
  if (!file) return;
  const uint8_t head[18] = {0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, (uint8_t)width, (uint8_t)(width >> 8),
                            (uint8_t)height, (uint8_t)(height >> 8), 32, 0x28};
  fwrite(head, 1, sizeof head, file);
  for (size_t i = 0; i < (size_t)width * height; i++) {
    const uint8_t bgra[4] = {rgba[i * 4 + 2], rgba[i * 4 + 1], rgba[i * 4], rgba[i * 4 + 3]};
    fwrite(bgra, 1, 4, file);
  }
  fclose(file);
}

static void writeMaterial(const tg_pbr_material* m, const char* folder, const char* name) {
  const char* kinds[] = {"colour", "normal", "mask", "scatter"};
  const tg_pbr_map* maps[] = {&m->base_colour, &m->normal, &m->mask, &m->scatter};
  for (int i = 0; i < 4; i++) {
    char path[1024];
    snprintf(path, sizeof path, "%s/%s-%s.tga", folder, name, kinds[i]);
    writeTga(path, maps[i]->texels, maps[i]->width, maps[i]->height);
    printf("%s\n", path);
  }
}

int main(int count, char** args) {
  const char* what = count > 1 ? args[1] : "Coconut Palm";
  const char* folder = count > 2 ? args[2] : ".";
  tg_pbr_material* material = NULL;
  if (!strcmp(what, "water")) {
    tg_pbr_water_desc desc = TG_INIT(tg_pbr_water_desc);
    tg_pbr_water_preset(&desc);
    if (tg_pbr_water(&desc, &material) != TG_OK) return fprintf(stderr, "%s\n", tg_pbr_last_error()), 1;
    writeMaterial(material, folder, "water");
    tg_pbr_destroy(material);
    return 0;
  }
  if (!strncmp(what, "soil:", 5)) {
    tg_ground ground = TG_INIT(tg_ground);
    tg_ground_preset("dirt", &ground);
    snprintf(ground.soil, sizeof ground.soil, "%s", what + 5);
    if (tg_pbr_soil(&ground, 1024, NULL, &material) != TG_OK) return fprintf(stderr, "%s\n", tg_pbr_last_error()), 1;
    writeMaterial(material, folder, what + 5);
    tg_pbr_destroy(material);
    return 0;
  }
  tg_recipe* recipe;
  if (tg_recipe_create(what, &recipe) != TG_OK) return fprintf(stderr, "%s\n", tg_last_error()), 1;
  tg_recipe_set_text(recipe, "detail", "closeup");
  tg_recipe_set_number(recipe, "resolution", 2048);
  tg_plant* plant;
  if (tg_grow(recipe, &plant) != TG_OK) return fprintf(stderr, "%s\n", tg_last_error()), 1;
  for (uint32_t k = 0; k < tg_plant_part_count(plant); k++) {
    tg_part part = TG_INIT(tg_part);
    tg_plant_part(plant, k, &part);
    if (!part.colour.width) continue;
    if (tg_pbr_from_part(&part, NULL, &material) != TG_OK) return fprintf(stderr, "%s\n", tg_pbr_last_error()), 1;
    writeMaterial(material, folder, part.is_leaf ? "leaves" : "wood");
    tg_pbr_destroy(material);
  }
  tg_plant_destroy(plant);
  tg_recipe_destroy(recipe);
  return 0;
}
