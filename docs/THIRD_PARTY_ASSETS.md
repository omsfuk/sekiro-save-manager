# Third-party visual assets

## Portraits shown in the app

The boss and elite medallions render the bundled `192x192` icon files in
`sekiro_manager/ui/assets/portraits/` (`boss_*.png`, `elite_*.png`). These are
head-and-shoulders crops; the round medallion framing works from them directly.

The `*_fandom*.png` / `*_fandom*.jpg` files in the same folder are full-body key
art and cutscene stills. Several of them were downloaded from the Sekiro: Shadows
Die Twice Wiki on Fandom while the portraits were being evaluated, but **they are
no longer referenced by the application**: the icon files above are used instead,
because full-body art cropped to a circle kept cutting heads off the badge wall
(the 破戒僧 真身 still in particular was a 1920x1080 cutscene frame of a figure
seen from behind, not the boss).

The Fandom wiki footer states that community content is available under CC BY-SA
unless otherwise noted. Where a `*_fandom*` file is derived from the wiki,
attribution is: Sekiro Wiki contributors; see the corresponding file page for the
source record and any file-specific notice.

| Bundled file | Source file | Article |
| --- | --- | --- |
| `wolf_hero_fandom.png` | [Sekiro.png](https://sekiro-shadows-die-twice.fandom.com/wiki/File:Sekiro.png) | [Sekiro](https://sekiro-shadows-die-twice.fandom.com/wiki/Sekiro) |

| Retained but unreferenced | Source file | Article |
| --- | --- | --- |
| `boss_gyoubu_fandom.png` | [Gyoubu-Masataka-Oniwa.png](https://sekiro-shadows-die-twice.fandom.com/wiki/File:Gyoubu-Masataka-Oniwa.png) | [Gyoubu Masataka Oniwa](https://sekiro-shadows-die-twice.fandom.com/wiki/Gyoubu_Masataka_Oniwa) |
| `boss_lady_butterfly_fandom.png` | [Lady Butterfly Infobox.png](https://sekiro-shadows-die-twice.fandom.com/wiki/File:Lady_Butterfly_Infobox.png) | [Lady Butterfly](https://sekiro-shadows-die-twice.fandom.com/wiki/Lady_Butterfly) |
| `boss_genichiro_fandom.png` | [Genichiro Close-up.png](https://sekiro-shadows-die-twice.fandom.com/wiki/File:Genichiro_Close-up.png) | [Genichiro Ashina](https://sekiro-shadows-die-twice.fandom.com/wiki/Genichiro_Ashina) |
| `boss_screen_monkeys_fandom.png` | [Folding Screen Monkey Purple.png](https://sekiro-shadows-die-twice.fandom.com/wiki/File:Folding_Screen_Monkey_Purple.png) | [Folding Screen Monkeys](https://sekiro-shadows-die-twice.fandom.com/wiki/Folding_Screen_Monkeys) |
| `boss_guardian_ape_fandom.png` | [Guardian Ape.png](https://sekiro-shadows-die-twice.fandom.com/wiki/File:Guardian_Ape.png) | [Guardian Ape](https://sekiro-shadows-die-twice.fandom.com/wiki/Guardian_Ape) |
| `boss_headless_ape_fandom.png` | [Headless Ape.png](https://sekiro-shadows-die-twice.fandom.com/wiki/File:Headless_Ape.png) | [Headless Ape](https://sekiro-shadows-die-twice.fandom.com/wiki/Headless_Ape) |
| `boss_corrupted_monk_fandom.png` | [Corrupted Monk.png](https://sekiro-shadows-die-twice.fandom.com/wiki/File:Corrupted_Monk.png) | [Corrupted Monk](https://sekiro-shadows-die-twice.fandom.com/wiki/Corrupted_Monk) |
| `boss_great_shinobi_owl_fandom.png` | [Great Shinobi - Owl.png](https://sekiro-shadows-die-twice.fandom.com/wiki/File:Great_Shinobi_-_Owl.png) | [Great Shinobi - Owl](https://sekiro-shadows-die-twice.fandom.com/wiki/Great_Shinobi_-_Owl) |
| `boss_owl_father_fandom.png` | [Owl (Father).png](https://sekiro-shadows-die-twice.fandom.com/wiki/File:Owl_%28Father%29.png) | [Owl (Father)](https://sekiro-shadows-die-twice.fandom.com/wiki/Owl_%28Father%29) |
| `boss_true_monk_fandom.jpg` | [True Monk Face.jpg](https://sekiro-shadows-die-twice.fandom.com/wiki/File:True_Monk_Face.jpg) | [True Monk](https://sekiro-shadows-die-twice.fandom.com/wiki/True_Monk) |
| `boss_divine_dragon_fandom.png` | [Divine Dragon.png](https://sekiro-shadows-die-twice.fandom.com/wiki/File:Divine_Dragon.png) | [Divine Dragon](https://sekiro-shadows-die-twice.fandom.com/wiki/Divine_Dragon) |
| `boss_isshin_shura_fandom.png` | [Isshin Ashina (Shura).png](https://sekiro-shadows-die-twice.fandom.com/wiki/File:Isshin_Ashina_%28Shura%29.png) | [Isshin Ashina (Shura)](https://sekiro-shadows-die-twice.fandom.com/wiki/Isshin_Ashina_%28Shura%29) |
| `boss_demon_of_hatred_fandom.png` | [Demon of Hatred.png](https://sekiro-shadows-die-twice.fandom.com/wiki/File:Demon_of_Hatred.png) | [Demon of Hatred](https://sekiro-shadows-die-twice.fandom.com/wiki/Demon_of_Hatred) |
| `boss_sword_saint_isshin_fandom.png` | [Isshin, Sword Saint 04.png](https://sekiro-shadows-die-twice.fandom.com/wiki/File:Isshin,_Sword_Saint_04.png) | [Isshin, the Sword Saint](https://sekiro-shadows-die-twice.fandom.com/wiki/Isshin,_the_Sword_Saint) |

Inner Genichiro, Father, and Isshin reuse the corresponding portrait above. No
separate file is bundled for those variants.

> **Provenance note.** The `192x192` `boss_*.png` / `elite_*.png` icons were
> already present in the initial commit and their upstream source has not been
> documented. If the project is distributed publicly, their licence should be
> established before shipping.

## Item & Skill Icons (`sekiro_manager/ui/assets/items/`)

The 224 transparent PNG icons in `sekiro_manager/ui/assets/items/` (healing gourds,
spirit emblems, prayer beads, boss memories and remnants, prosthetic tools, combat
arts, ninjutsu, esoteric texts, outfits, and key relics) are sourced from the
[Sekiro: Shadows Die Twice Wiki on Fandom](https://sekiro-shadows-die-twice.fandom.com/wiki/Sekiro:_Shadows_Die_Twice_Wiki)
and rescaled locally to `160x160` PNGs. Community content on the Fandom wiki is
available under CC BY-SA unless otherwise noted; attribution is to Sekiro Wiki
contributors.

## Fonts

| Bundled file | License | Source |
| --- | --- | --- |
| `fonts/MaShanZheng-Regular.ttf` | SIL Open Font License 1.1 (OFL-1.1) | [Google Fonts — Ma Shan Zheng](https://github.com/google/fonts/tree/main/ofl/mashanzheng) |
