# English Oak · seed 5221

The specimen represents an open-grown summer oak. TreeGen Native supplied the branching structure, root system and initial leaf positions. The final mesh retains the lean and lower forks of the selected old-habit recipe. The recipe asks for 10.8 m of growth. The actual geometry reaches 11.44 m above the ground plane.

[Interactive comparisons](https://samg-coder.github.io/English-Oak/) · [Measured geometry](../measurements.json) · [Recipe and mesh counts](../specimen.json)

## Tree form

| Feature | Model | Field comparison |
| --- | ---: | --- |
| Height | 11.44 m | 13.0 m |
| Crown widths | 15.73 × 17.00 m | 17.0 × 19.0 m |
| Mean width ÷ height | 1.43 | 1.38 |
| Trunk diameter | 1.108 m | 1.40 m |

The comparison is tree T5 in the [Botley West veteran tree survey](https://nsip-documents.planninginspectorate.gov.uk/published-documents/EN010147-000993-PINS%20Action%20Point%20No.%2021%20-%20Veteran%20Tree%20Survey%20Report.pdf#page=14). Its four measured radii give 8 + 9 m and 10 + 9 m. T5 is a former pollard with decay. It offers a sense of proportion for a broad, low tree in a field. The model has its own structure and no assigned age.

The model dimensions use the outer limits of the curved leaf meshes, including the narrow transparent margins of the leaf atlas. The reported trunk diameter is the diameter of a circle with the same area as the horizontal trunk section 1.30 m above ground. Lean and furrows affect that result. The lowest of 26 scaffold limbs begins at a centre height of 2.22 m. A branch centre and a field measurement of clear space under a crown describe different things.

[Scharnweber and colleagues (2019)](https://doi.org/10.1016/j.dendro.2019.04.001) compared 43 solitary oaks with 34 forest trees in northern Germany. Their solitary trees tended to grow wider crowns on shorter, thicker stems. That supported keeping the low spreading habit. The [Wollaton Park oak photographs](https://friendsofwollatonpark.org.uk/wollaton-park-wildlife/wollaton-park-trees/tree-gallery/oak-trees/) informed the broken outline and concentrated summer growth near the ends of exposed shoots. The [European Atlas of Forest Tree Species](https://forest.jrc.ec.europa.eu/media/atlas/Quercus_robur_petraea.pdf#page=1) informed the irregular forks and long, fissured blocks in the bark.

## Leaves

| Character | Model mean | Lowest to highest population mean |
| --- | ---: | ---: |
| Blade length | 116.2 mm | 95.8–128.8 mm |
| Maximum width | 74.2 mm | 59.8–87.6 mm |
| Petiole | 7.6 mm | 4.1–9.6 mm |
| Leaf area | 57.0 cm² | 35.67–64.25 cm² |

[Kesić and colleagues (2026), methods §2.2 and Table 3](https://scindeks-clanci.ceon.rs/data/pdf/0563-9034/2026/0563-90342617057K.pdf#page=6) measured leaves from 11 populations, with 10 trees per population and 20 healthy, sunlit upper-canopy leaves per tree. The right column is the span of those 11 population means. Individual leaves can vary much more. The model uses the entire crown, including shadowed leaves and simulated insect damage, so agreement of the means is a scale check only.

A separate check restricted the sample to the 92,461 leaves attached in the top third of the tree. That sample averaged 115.5 × 73.9 mm, with a 7.58 mm petiole and 56.38 cm² of one-sided area. Height alone cannot reproduce the paper’s selection for sun exposure and health.

The initial digital petiole averaged about 12 mm. I shortened the distance between the stem and the blade junction, retaining the small ears on either side. Each of four atlas shapes has five or six rounded lobes per side. [VicFlora](https://vicflora.rbg.vic.gov.au/flora/taxon/b7415528-aa5c-435d-a13c-a2b33d726385) describes three to seven per side and petioles of 5–10 mm.

The measurement script follows the curved midrib from the blade junction to the last opaque row, then measures width across the two sides of the fold at the broadest atlas row. Area sums the triangles on one side, weighted by the fraction of each triangle covered at an alpha threshold of 0.5. That includes the short petiole. The resulting 189,731 leaves have an estimated 1,081 m² of one-sided surface. This geometric estimate includes overlapping leaves. It does not predict the amount of light intercepted.

## Acorns

The tree carries 28 singles and 30 pairs. The 88 modeled fruits average 25.2 mm from the base of the cup to the tip, with a 14.3 mm nut diameter and 7.2 mm cup height. The modeled paths from twig to fruit measure 45.9–84.5 mm, including the split on paired stalks.

[Flora of North America](https://www.efloras.org/florataxon.aspx?flora_id=1&taxon_id=210001863) describes nut widths of 12–20 mm and stalks usually 35–65 mm, with a wider reported range of 25–100 mm. Some modeled stalks exceed the usual range. The model also includes a few nuts slightly under 12 mm wide. [VicFlora](https://vicflora.rbg.vic.gov.au/flora/taxon/b7415528-aa5c-435d-a13c-a2b33d726385) describes singles or pairs and acorns 20–40 mm long. A cup-to-tip measurement includes the cup, so it cannot be equated directly with a study of isolated nut length. The number and distribution of fruits are artistic choices.

## How the visual references were used

1. [Early Cycles render](cycles-study.png) shows the initial meadow and crown.
2. [ImageGen study](imagegen-study.png) is an edit of that frame made with the [recorded prompt](prompt.txt). It suggested fuller shoot tips, smaller hedgerow silhouettes and more depth across the fields.
3. [Final Cycles view](../renders/study.png) shows the new 3D geometry and lighting in the same 3:2 composition. The [1440p view](../renders/field.png) gives the cast shadow more room.

The render uses an adjustable sky, procedural clouds, grass and flowers instanced across a modeled slope. Hedges and hills use simplified geometry and atmospheric shading for distance. The generated study and real photographs supplied visual guidance only. All model textures and all pixels in the final render set come from the procedural build and Cycles.


