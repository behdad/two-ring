/* HarfBuzz for the page, as WebAssembly: load a font, then shape lines with it.
 *
 * Glyphs come back as characters that the font draws them for, so that the page can show them as text in the same
 * font.  One without a character shows nothing, and is left out. */
#include <hb.h>
#include <cstdlib>

static hb_font_t *font;
static hb_map_t *character_of;
static hb_buffer_t *buffer;
static hb_codepoint_t *characters;

extern "C" {

__attribute__((export_name ("allocate")))
void *allocate (unsigned size) { return malloc (size); }

__attribute__((export_name ("load")))
void load (const char *data, unsigned size)
{
  hb_blob_t *blob = hb_blob_create (data, size, HB_MEMORY_MODE_READONLY, nullptr, nullptr);
  hb_face_t *face = hb_face_create (blob, 0);
  font = hb_font_create (face);
  buffer = hb_buffer_create ();

  hb_map_t *glyph_of = hb_map_create ();
  hb_face_collect_nominal_glyph_mapping (face, glyph_of, nullptr);
  character_of = hb_map_create ();
  int index = -1;
  hb_codepoint_t character, glyph;
  while (hb_map_next (glyph_of, &index, &character, &glyph))
    if (!hb_map_has (character_of, glyph) || character < hb_map_get (character_of, glyph))
      hb_map_set (character_of, glyph, character);
}

/* Returns how many characters there are at result (). */
__attribute__((export_name ("shape")))
unsigned shape (const char *text, unsigned length)
{
  hb_buffer_reset (buffer);
  hb_buffer_add_utf8 (buffer, text, length, 0, length);
  hb_buffer_guess_segment_properties (buffer);
  hb_shape (font, buffer, nullptr, 0);

  unsigned glyph_count, count = 0;
  const hb_glyph_info_t *glyphs = hb_buffer_get_glyph_infos (buffer, &glyph_count);
  characters = (hb_codepoint_t *) realloc (characters, (glyph_count + 1) * sizeof (hb_codepoint_t));
  for (unsigned i = 0; i < glyph_count; i++)
    if (hb_map_has (character_of, glyphs[i].codepoint))
      characters[count++] = hb_map_get (character_of, glyphs[i].codepoint);
  return count;
}

__attribute__((export_name ("result")))
const hb_codepoint_t *result () { return characters; }

}
