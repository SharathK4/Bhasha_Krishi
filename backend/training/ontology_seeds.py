"""Curated seed lexicon for the agricultural ontology.

Format per line:  canonical | aliases (comma separated, any script) | meta (key=value;...)
Aliases were curated from (a) the official Kisan Call Centre crop taxonomy (e.g. "Paddy (Dhan)",
"Pigeon pea (red gram/arhar/tur)"), (b) spellings attested in real KCC farmer queries and expert
answers (mined in `build_ontology.py`, which also records how often every alias occurs), and
(c) standard Hindi agronomic terms used by ICAR / KVK extension literature. Regional-language
crop names are added automatically from Wikidata (CC0) in `build_ontology.py`.
"""

CROPS = """
rice | paddy, dhan, dhaan, jhona, jhone, झोना, dhaan ki fasal, chawal, chaval, chawal ki kheti, dhan ki fasal, धान, चावल, बासमती, basmati | sci=Oryza sativa;season=kharif;kcc=Paddy (Dhan)
wheat | gehu, gehun, gehoon, genhu, gahu, gehu ki fasal, गेहूं, गेहूँ, गेहू | sci=Triticum aestivum;season=rabi;kcc=Wheat
maize | makka, makkai, makai, corn, bhutta, मक्का, मकई, भुट्टा | sci=Zea mays;season=kharif;kcc=Maize (Makka)
cotton | kapas, narma, kapaas, rui, कपास, नरमा | sci=Gossypium hirsutum;season=kharif;kcc=Cotton (Kapas)
sugarcane | ganna, ganne, ganne ki fasal, ikh, ikhu, ऊख, गन्ना, गन्ने | sci=Saccharum officinarum;season=annual;kcc=Sugarcane (Noble Cane)
chilli | mirch, mirchi, hari mirch, lal mirch, chillies, chilly, chili, मिर्च, मिर्ची | sci=Capsicum annuum;season=kharif;kcc=Chillies
tomato | tamatar, tamater, tomatar, tomato ki kheti, टमाटर | sci=Solanum lycopersicum;season=all;kcc=Tomato
potato | aalu, aloo, alu, aaloo, allu, potatoes, आलू | sci=Solanum tuberosum;season=rabi;kcc=Potato
onion | pyaj, pyaz, pyaaz, piyaj, kanda, dungri, प्याज, कांदा | sci=Allium cepa;season=rabi;kcc=Onion
garlic | lahsun, lehsun, lasun, lahsan, लहसुन | sci=Allium sativum;season=rabi;kcc=Garlic
brinjal | baingan, baigan, bagan, bengan, began, eggplant, aubergine, बैंगन, भटा | sci=Solanum melongena;season=all;kcc=Brinjal
okra | bhindi, bhendi, ladyfinger, lady finger, bhindi ki fasal, भिंडी | sci=Abelmoschus esculentus;season=kharif;kcc=Bhindi(Okra/Ladysfinger)
cauliflower | phool gobhi, phoolgobhi, gobhi, gobi, फूलगोभी, गोभी | sci=Brassica oleracea var. botrytis;season=rabi;kcc=Cauliflower
cabbage | patta gobhi, bandh gobhi, band gobhi, पत्ता गोभी, बंद गोभी | sci=Brassica oleracea var. capitata;season=rabi;kcc=Cabbage
mustard | sarso, sarson, sarsoon, rai, toria, raya, सरसों, राई, तोरिया | sci=Brassica juncea;season=rabi;kcc=Mustard
chickpea | chana, channa, gram, bengal gram, kabuli chana, desi chana, चना, काबुली चना | sci=Cicer arietinum;season=rabi;kcc=Bengal Gram (Gram/Chick Pea/Kabuli/Chana)
pigeon pea | arhar, tur, toor, tuar, red gram, redgram, अरहर, तुअर | sci=Cajanus cajan;season=kharif;kcc=Pigeon pea (red gram/arhar/tur)
green gram | moong, mung, moong bean, mung bean, मूंग | sci=Vigna radiata;season=kharif;kcc=Green Gram (Moong Bean/ Moong)
black gram | urad, urd, udad, urad dal, उड़द, उरद | sci=Vigna mungo;season=kharif;kcc=Black Gram (urd bean)
lentil | masoor, masur, मसूर | sci=Lens culinaris;season=rabi;kcc=Lentil (Masur)
soybean | soyabean, soya bean, soya, soyabin, bhat, सोयाबीन | sci=Glycine max;season=kharif;kcc=Soybean (bhat)
groundnut | moongphali, mungfali, mungphali, peanut, singdana, मूंगफली | sci=Arachis hypogaea;season=kharif;kcc=Groundnut (pea nut/mung phalli)
pearl millet | bajra, bajara, bajri, बाजरा | sci=Pennisetum glaucum;season=kharif;kcc=Pearl Millet (Bajra/Bulrush Millet/Spiked Millet)
sorghum | jowar, jwar, juar, jawar, ज्वार | sci=Sorghum bicolor;season=kharif;kcc=Sorghum (Jowar/Great Millet)
finger millet | ragi, mandua, nachni, madua, रागी, मंडुआ | sci=Eleusine coracana;season=kharif;kcc=FingerMillet  (Ragi/Mandika)
barley | jau, jaun, जौ | sci=Hordeum vulgare;season=rabi;kcc=Barley (Jau)
sesame | til, tilli, gingelly, sesamum, तिल | sci=Sesamum indicum;season=kharif;kcc=Sesame (Gingelly/Til)/Sesamum
castor | arandi, arand, rendi, अरंडी | sci=Ricinus communis;season=kharif;kcc=Castor (Rehri, Rendi, Arandi)
sunflower | surajmukhi, suryamukhi, सूरजमुखी | sci=Helianthus annuus;season=rabi;kcc=Sunflower (suryamukhi)
linseed | alsi, tisi, अलसी | sci=Linum usitatissimum;season=rabi;kcc=Linseed (alsi)
cluster bean | guar, gwar, gawar, ग्वार | sci=Cyamopsis tetragonoloba;season=kharif;kcc=Guar
cumin | jeera, jira, zeera, जीरा | sci=Cuminum cyminum;season=rabi;kcc=Cumin
coriander | dhaniya, dhania, धनिया | sci=Coriandrum sativum;season=rabi;kcc=Coriander
fenugreek | methi, मेथी | sci=Trigonella foenum-graecum;season=rabi;kcc=Fenugreek
fennel | saunf, sonf, सौंफ | sci=Foeniculum vulgare;season=rabi;kcc=Fennel
turmeric | haldi, हल्दी | sci=Curcuma longa;season=kharif;kcc=Turmeric
ginger | adrak, अदरक | sci=Zingiber officinale;season=kharif;kcc=Ginger
pea | matar, mattar, मटर | sci=Pisum sativum;season=rabi;kcc=Pea (Vegetable)
cucumber | kheera, khira, खीरा | sci=Cucumis sativus;season=zaid;kcc=Cucumber
bottle gourd | lauki, ghiya, dudhi, लौकी | sci=Lagenaria siceraria;season=zaid;kcc=Bottle Gourd
bitter gourd | karela, करेला | sci=Momordica charantia;season=zaid;kcc=Bitter Gourd
ridge gourd | tori, turai, torai, तोरई | sci=Luffa acutangula;season=zaid;kcc=Ridge Gourd
pumpkin | kaddu, sitaphal, कद्दू | sci=Cucurbita moschata;season=zaid;kcc=Pumpkin
watermelon | tarbooz, tarbuj, तरबूज | sci=Citrullus lanatus;season=zaid;kcc=Watermelon
muskmelon | kharbuja, kharbooja, खरबूजा | sci=Cucumis melo;season=zaid;kcc=Musk Melon
pointed gourd | parwal, parval, परवल | sci=Trichosanthes dioica;season=zaid;kcc=Pointed Gourd
radish | mooli, muli, मूली | sci=Raphanus sativus;season=rabi;kcc=Radish
carrot | gajar, गाजर | sci=Daucus carota;season=rabi;kcc=Carrot
spinach | palak, पालक | sci=Spinacia oleracea;season=rabi;kcc=Spinach (Palak)
capsicum | shimla mirch, bell pepper, pepper bell, शिमला मिर्च | sci=Capsicum annuum (bell);season=all;kcc=Capsicum
mango | aam, aam ka ped, aamra, आम | sci=Mangifera indica;season=perennial;kcc=Mango
banana | kela, kele, केला | sci=Musa spp.;season=perennial;kcc=Banana
citrus | nimbu, nibu, lemon, lime, santra, orange, mosambi, kinnow, नींबू, संतरा, मौसमी | sci=Citrus spp.;season=perennial;kcc=Citrus
guava | amrud, amrood, jaam, अमरूद | sci=Psidium guajava;season=perennial;kcc=Guava
pomegranate | anar, अनार | sci=Punica granatum;season=perennial;kcc=Pomegranate
papaya | papita, पपीता | sci=Carica papaya;season=perennial;kcc=Papaya
apple | seb, sev, सेब | sci=Malus domestica;season=perennial;kcc=Apple
grape | angoor, angur, अंगूर | sci=Vitis vinifera;season=perennial;kcc=Grape
coconut | nariyal, नारियल | sci=Cocos nucifera;season=perennial;kcc=Coconut
arecanut | supari, सुपारी | sci=Areca catechu;season=perennial;kcc=Arecanut
mentha | pudina, mint, japanese mint, पुदीना, मेंथा | sci=Mentha arvensis;season=rabi;kcc=Mentha
jute | pat, patsan, जूट | sci=Corchorus spp.;season=kharif;kcc=Jute
tea | chai, चाय | sci=Camellia sinensis;season=perennial;kcc=Tea
coffee | kaafi, कॉफी | sci=Coffea arabica;season=perennial;kcc=Coffee
peach | aadu, आड़ू | sci=Prunus persica;season=perennial;kcc=Peach
strawberry | strawberi, स्ट्रॉबेरी | sci=Fragaria x ananassa;season=rabi;kcc=Strawberry
cherry | cherry, चेरी | sci=Prunus avium;season=perennial;kcc=Cherry
blueberry | blueberry, ब्लूबेरी | sci=Vaccinium corymbosum;season=perennial;kcc=Blueberry
raspberry | raspberry, रास्पबेरी | sci=Rubus idaeus;season=perennial;kcc=Raspberry
squash | squash, tinda, टिंडा | sci=Cucurbita pepo;season=zaid;kcc=Indian Squash (Tinda/Round Melon)
marigold | genda, गेंदा | sci=Tagetes erecta;season=all;kcc=Marigold
cowpea | lobia, lobiya, barbati, लोबिया | sci=Vigna unguiculata;season=kharif;kcc=Cowpea (Vegetable)
berseem | barseem, बरसीम | sci=Trifolium alexandrinum;season=rabi;kcc=Barseem
drumstick | sahjan, moringa, sehjan, सहजन | sci=Moringa oleifera;season=perennial;kcc=Drum Stick
"""

PESTS = """
stem borer | tana chhedak, tana chedak, tana bedhak, stem borrer, stemborer, yellow stem borer, pink stem borer, तना छेदक, तना बेधक | sci=Scirpophaga incertulas;crops=rice,maize,sugarcane
leaf folder | patti lapetak, patta lapetak, leaf roller, पत्ती लपेटक | sci=Cnaphalocrocis medinalis;crops=rice
brown plant hopper | bhura phudka, bph, plant hopper, brown leaf hopper, फुदका, भूरा फुदका | sci=Nilaparvata lugens;crops=rice
gundhi bug | gandhi bug, gandhi kida, rice earhead bug, earhead bug, गंधी बग | sci=Leptocorisa acuta;crops=rice
rice hispa | hispa, हिस्पा | sci=Dicladispa armigera;crops=rice
gall midge | gall makkhi, gal midge, गॉल मिज | sci=Orseolia oryzae;crops=rice
whitefly | white fly, safed makkhi, safed makhi, safed makkhi, सफेद मक्खी | sci=Bemisia tabaci;crops=cotton,tomato,chilli,okra,brinjal
aphid | aphids, mahu, maahu, mahoo, maho, mahun, chepa, chepa kida, affids, माहू, चेपा | sci=Aphididae;crops=mustard,wheat,cotton,vegetables
jassid | jassids, tela, hara tela, leaf hopper, leafhopper, green leaf hopper, तेला, हरा तेला | sci=Amrasca biguttula;crops=cotton,okra,brinjal
thrips | thrip, thirps, thirips, trips, थ्रिप्स | sci=Thrips tabaci;crops=onion,chilli,cotton
mite | mites, red spider mite, red mite, spider mite, lal makdi, makdi, panicle mite, माइट, लाल मकड़ी | sci=Tetranychus urticae;crops=chilli,brinjal,tomato
mealy bug | mealybug, mili bug, mealy bugs, chikta, मिलीबग | sci=Phenacoccus solenopsis;crops=cotton,mango,papaya
termite | termites, deemak, dimak, deemag, udhai, दीमक | sci=Odontotermes obesus;crops=wheat,sugarcane,groundnut
white grub | safed gidar, safed gindar, gidar, sundi gidar, kurmula, सफेद गिडार | sci=Holotrichia consanguinea;crops=groundnut,sugarcane
cutworm | cut worm, katua, katua sundi, कटुआ | sci=Agrotis ipsilon;crops=potato,gram
fall armyworm | fall army worm, faw, armyworm, army worm, sainik keet, फॉल आर्मीवर्म | sci=Spodoptera frugiperda;crops=maize
pod borer | gram pod borer, phali chhedak, fali chhedak, helicoverpa, chana sundi, फली छेदक | sci=Helicoverpa armigera;crops=chickpea,pigeon pea
fruit borer | phal chhedak, fal chhedak, fruit and shoot borer, shoot and fruit borer, फल छेदक | sci=Leucinodes orbonalis;crops=brinjal,tomato,okra
pink bollworm | gulabi sundi, gulabi illi, bollworm, bollworms, गुलाबी सुंडी | sci=Pectinophora gossypiella;crops=cotton
tobacco caterpillar | spodoptera, tobacco caterpillars, leaf eating caterpillar | sci=Spodoptera litura;crops=soybean,groundnut,cotton
hairy caterpillar | bal wali sundi, baalon wali sundi, बालों वाली सुंडी | sci=Spilarctia obliqua;crops=groundnut,pulses
caterpillar | caterpillars, catterpillar, caterpiller, sundi, soondi, sudi, illi, ili, larva, सुंडी, इल्ली | sci=Lepidoptera larvae;crops=many
fruit fly | phal makkhi, fal makhi, फल मक्खी | sci=Bactrocera cucurbitae;crops=cucurbits,mango,guava
red pumpkin beetle | lal kaddu bhrung, kaddu beetle, लाल कद्दू भृंग | sci=Aulacophora foveicollis;crops=cucurbits
leaf miner | leaf minor, surangi keet, सुरंगी कीट | sci=Liriomyza trifolii;crops=tomato,citrus
early shoot borer | shoot borer, top borer, top shoot borer, agola bedhak, agoal bedhak, अगोला बेधक | sci=Chilo infuscatellus;crops=sugarcane
pyrilla | pyrila, पायरिला | sci=Pyrilla perpusilla;crops=sugarcane
girdle beetle | gardle beetle, girdal beetle, चक्र भृंग | sci=Obereopsis brevis;crops=soybean
semilooper | semi looper, सेमीलूपर | sci=Chrysodeixis acuta;crops=soybean
diamondback moth | dbm, diamond back moth, हीरक पृष्ठ पतंगा | sci=Plutella xylostella;crops=cabbage,cauliflower
mustard sawfly | sawfly, आरा मक्खी | sci=Athalia lugens;crops=mustard
painted bug | painted bug, chitkabra kida, पेंटेड बग | sci=Bagrada hilaris;crops=mustard
rodent | rat, rats, chuha, chuhe, chooha, rodents, चूहा, चूहे | sci=Rattus spp.;crops=many
nematode | nematodes, sutrakrimi, root knot nematode, सूत्रकृमि | sci=Meloidogyne spp.;crops=vegetables
locust | grasshopper, tidda, tiddi, tidde, टिड्डा, टिड्डी | sci=Schistocerca gregaria;crops=many
mango hopper | mango hoppers, bhunga, फुदका | sci=Idioscopus spp.;crops=mango
shoot fly | shootfly, तना मक्खी | sci=Atherigona soccata;crops=sorghum,maize
blister beetle | blister beetles, फफोला भृंग | sci=Mylabris pustulata;crops=pulses
sucking pest | sucking pests, rasa chusak keet, ras chusak, रस चूसक कीट | sci=Hemiptera (group);crops=many
insect pest | kida, keeda, kide, keede, keet, kit, kira, insect, insects, कीड़ा, कीड़े, कीट | sci=Insecta (generic);crops=many
"""

DISEASES = """
blast | rice blast, leaf blast, neck blast, jhonka, jhonka rog, gardan tod, gardan tod rog, ब्लास्ट, झोंका, गर्दन तोड़ | sci=Magnaporthe oryzae;type=fungal;crops=rice
sheath blight | seath blight, sheat blight, sheath jhulsa, शीथ ब्लाइट, पर्णच्छद झुलसा | sci=Rhizoctonia solani;type=fungal;crops=rice
bacterial leaf blight | blb, bacterial blight, bacterial leaf blight, jivanu jhulsa, jeevanu jhulsa, जीवाणु झुलसा | sci=Xanthomonas oryzae pv. oryzae;type=bacterial;crops=rice
brown spot | brown leaf spot, bhura dhabba, bhura dhabba rog, भूरा धब्बा | sci=Bipolaris oryzae;type=fungal;crops=rice
false smut | kandua, kandua rog, laldi, haldi rog, consua, kansua, हल्दी रोग, कंडुआ | sci=Ustilaginoidea virens;type=fungal;crops=rice
tungro | rice tungro, tungro virus, टुंग्रो | sci=Rice tungro bacilliform/spherical virus;type=viral;crops=rice
khaira | khaira rog, khaira disease, zinc deficiency, जिंक की कमी, खैरा | sci=Zinc deficiency;type=nutritional;crops=rice
sheath rot | seath rot, पर्णच्छद सड़न | sci=Sarocladium oryzae;type=fungal;crops=rice
yellow rust | stripe rust, peela ratua, pila ratua, peeli kungi, pili kungi, peela rog, पीला रतुआ | sci=Puccinia striiformis;type=fungal;crops=wheat
brown rust | leaf rust, bhura ratua, भूरा रतुआ | sci=Puccinia triticina;type=fungal;crops=wheat
rust | ratua, kungi, gerua, रतुआ, गेरुआ | sci=Pucciniales;type=fungal;crops=many
loose smut | anavrit kandua, smut, कंडुआ | sci=Ustilago tritici;type=fungal;crops=wheat
powdery mildew | chhachya, chhachiya, safed chura, safed churni, chura rog, chhachhya, चूर्णिल आसिता, छाछ्या | sci=Erysiphales;type=fungal;crops=pea,cucurbits,mango,grape
downy mildew | mridu romil asita, मृदु रोमिल आसिता | sci=Peronosporaceae;type=oomycete;crops=grape,cucurbits,bajra
late blight | pichheta jhulsa, pichhata jhulsa, late blite, पछेती झुलसा | sci=Phytophthora infestans;type=oomycete;crops=potato,tomato
early blight | agheta jhulsa, agheti jhulsa, early blite, अगेती झुलसा | sci=Alternaria solani;type=fungal;crops=potato,tomato
blight | jhulsa, jhulsa rog, jhulasa, jhulsha, blite, झुलसा | sci=various;type=fungal;crops=many
alternaria blight | alternaria, alternaria leaf spot, अल्टरनेरिया | sci=Alternaria brassicae;type=fungal;crops=mustard
white rust | safed ratua, सफेद रतुआ | sci=Albugo candida;type=oomycete;crops=mustard
leaf curl | leaf curl virus, leaf carl, leaf curling, patti marod, patta marod, kukda, kokdya, murda rog, पत्ती मरोड़, कुकड़ा | sci=Begomovirus;type=viral;crops=chilli,tomato,cotton,papaya
yellow vein mosaic | yvm, yellow vein, pila shira mosaic, पीली शिरा मोज़ेक | sci=Bhendi yellow vein mosaic virus;type=viral;crops=okra
yellow mosaic | peela mosaic, pila mosaic, peela rog, पीला मोज़ेक | sci=Mungbean yellow mosaic virus;type=viral;crops=green gram,black gram,soybean
mosaic | mosaic virus, chitti rog, मोज़ेक | sci=various viruses;type=viral;crops=many
wilt | ukhtha, ukatha, ukheda, ukhta, wilt disease, fusarium wilt, उकठा, म्लानि | sci=Fusarium oxysporum;type=fungal;crops=chickpea,pigeon pea,cotton,tomato
bacterial wilt | jivanu ukhtha, जीवाणु उकठा | sci=Ralstonia solanacearum;type=bacterial;crops=tomato,brinjal,potato
root rot | jad galan, jad sadan, jad sad, root rot disease, जड़ गलन, जड़ सड़न | sci=Rhizoctonia/Fusarium spp.;type=fungal;crops=many
stem rot | tana galan, tana sadan, stem rot disease, तना गलन | sci=Sclerotium/Sclerotinia spp.;type=fungal;crops=mustard,groundnut,rice
collar rot | collar rot disease, कॉलर रॉट | sci=Sclerotium rolfsii;type=fungal;crops=chickpea,groundnut
damping off | aardra galan, nursery galan, आर्द्र गलन | sci=Pythium spp.;type=oomycete;crops=vegetable nurseries
anthracnose | anthracnose disease, श्यामवर्ण | sci=Colletotrichum spp.;type=fungal;crops=chilli,mango,beans
die back | dieback, शीर्ष मरण | sci=Colletotrichum capsici;type=fungal;crops=chilli,citrus
red rot | lal sadan, laal sadan, लाल सड़न | sci=Colletotrichum falcatum;type=fungal;crops=sugarcane
tikka | tikka disease, tikka rog, leaf spot of groundnut, टिक्का | sci=Cercospora arachidicola;type=fungal;crops=groundnut
leaf spot | leaf spots, patti dhabba, patti par dhabbe, पत्ती धब्बा | sci=various;type=fungal;crops=many
purple blotch | baingani dhabba, बैंगनी धब्बा | sci=Alternaria porri;type=fungal;crops=onion
citrus canker | canker, kanker, कैंकर | sci=Xanthomonas citri;type=bacterial;crops=citrus
gummosis | gond rog, गोंद रोग | sci=Phytophthora spp.;type=oomycete;crops=citrus,mango
citrus greening | huanglongbing, hlb, greening, ग्रीनिंग | sci=Candidatus Liberibacter asiaticus;type=bacterial;crops=citrus
apple scab | scab, स्कैब | sci=Venturia inaequalis;type=fungal;crops=apple
black rot | black rot disease, काला सड़न | sci=Botryosphaeria obtusa / Guignardia bidwellii;type=fungal;crops=apple,grape
cedar apple rust | apple rust | sci=Gymnosporangium juniperi-virginianae;type=fungal;crops=apple
esca | black measles, esca disease | sci=Phaeomoniella/Phaeoacremonium spp.;type=fungal;crops=grape
northern leaf blight | turcicum leaf blight, nlb, टर्सिकम झुलसा | sci=Exserohilum turcicum;type=fungal;crops=maize
common rust | maize rust, makka ratua | sci=Puccinia sorghi;type=fungal;crops=maize
gray leaf spot | grey leaf spot, cercospora leaf spot | sci=Cercospora zeae-maydis;type=fungal;crops=maize
septoria leaf spot | septoria | sci=Septoria lycopersici;type=fungal;crops=tomato
target spot | target leaf spot | sci=Corynespora cassiicola;type=fungal;crops=tomato
leaf mold | leaf mould | sci=Passalora fulva;type=fungal;crops=tomato
bacterial spot | bacterial leaf spot, jivanu dhabba | sci=Xanthomonas spp.;type=bacterial;crops=tomato,capsicum,peach
leaf scorch | scorch | sci=Diplocarpon earlianum;type=fungal;crops=strawberry
sigatoka | sigatoka leaf spot, सिगाटोका | sci=Mycosphaerella musicola;type=fungal;crops=banana
panama wilt | panama disease, पनामा उकठा | sci=Fusarium oxysporum f. sp. cubense;type=fungal;crops=banana
little leaf | little leaf disease, छोटी पत्ती | sci=Phytoplasma;type=phytoplasma;crops=brinjal
sterility mosaic | banjh rog, बांझ रोग | sci=Pigeonpea sterility mosaic virus;type=viral;crops=pigeon pea
fungal disease | fungal attack, fungus, funjal disease, fangle disease, fungal infection, fafund, phaphund, फफूंद, फफूंदी | sci=Fungi (generic);type=fungal;crops=many
"""

SYMPTOMS = """
yellowing | peela pan, pila pan, pilapan, peelapan, patti peeli, pattiyan peeli, pattiya pili, yellow leaves, yellow leaf, yellowness, yellowish leaf, leaf yellowing, पीलापन, पत्तियां पीली, patte peele, patta peela, patti pili, peele pad, peeli pad, pile pad, pili pad, peele ho, peeli ho, pila ho, peela ho, peeli padna, peele pad rahe, leaves turning yellow, पत्ते पीले, पत्ती पीली, पीली पड़, पीले पड़ | organ=leaf
wilting | murjhana, murjha raha, murjha rahi, sookh raha, mrjhana, wilting, मुरझाना, सूखना, murjha, murjhaa, murjhai, murjha gaye, murjha gayi, murjhane, wilt, मुरझा, मुरझा रही, मुरझा रहे | organ=plant
leaf curling | patti mudna, pattiyan mud rahi, patti murna, curling, पत्ती मुड़ना, patti mud rahi, patte mud rahe, mud rahi, leaf curl, पत्ती मुड़, पत्ते मुड़ | organ=leaf
spots on leaves | dhabbe, dhabba, daag, spots, brown spots, black spots, kale dhabbe, bhure dhabbe, धब्बे, दाग | organ=leaf
drying | sukhna, sookhna, sukh rahi, sukh raha, drying, सूखना, sukh gaye, sookh gaye, sukh gayi, sookh rahi, sukh rahe, सूख रहे, सूख रही | organ=plant
rotting | sadna, sad raha, galan, gal raha, sadan, rotting, सड़न, गलन, sad rahi, sad rahe, gal rahi, gal rahe, सड़ रही, गल रही | organ=plant
flower drop | phool girna, phool gir rahe, phool jhadna, phool jhad, flower dropping, flower droping, flower falling, फूल गिरना, फूल झड़ना | organ=flower
fruit drop | phal girna, fal girna, phal jhadna, fruit dropping, fruit falling, फल गिरना, फल झड़ना | organ=fruit
stunted growth | badhwar ruk gayi, growth nahi, vikas nahi, poor growth, less growth, बढ़वार रुकना | organ=plant
holes in leaves | patton me chhed, pattiyon me chhed, chhed, holes, पत्तों में छेद | organ=leaf
white powder | safed powder, safed chura, white powder, सफेद पाउडर | organ=leaf
empty grains | bali kali, bali safed, bal kali, dane nahi bhar rahe, chaffy grain, खाली बाली | organ=panicle
reddening | patti lal, lal patti, red leaf, reddening, पत्ती लाल | organ=leaf
less fruiting | kam phal, kam fal, less fruiting, poor fruit set, कम फल | organ=fruit
fruit cracking | phal phatna, fal fatna, cracking, फल फटना | organ=fruit
"""

FERTILIZERS = """
urea | yuria, yuriya, uria, यूरिया | nutrient=N 46%
dap | diammonium phosphate, di ammonium phosphate, di-ammonium phosphate, डीएपी, डी.ए.पी. | nutrient=N 18% P2O5 46%
mop | muriate of potash, potash, potas, पोटाश, म्यूरेट ऑफ पोटाश | nutrient=K2O 60%
ssp | single super phosphate, super phosphate, superphosphate, सिंगल सुपर फास्फेट | nutrient=P2O5 16% S 11%
npk | npk complex, complex fertilizer, एनपीके | nutrient=varies by grade
zinc sulphate | zinc, jinc, zink, zinc sulfate, जिंक सल्फेट, जिंक | nutrient=Zn 21% / 33%
ferrous sulphate | iron sulphate, feso4, फेरस सल्फेट | nutrient=Fe 19%
magnesium sulphate | magnesium, mgso4, मैग्नीशियम सल्फेट | nutrient=Mg 9.6%
boron | borax, boric acid, बोरॉन, बोरेक्स | nutrient=B
gypsum | jipsam, जिप्सम | nutrient=Ca, S
ammonium sulphate | amonium sulphate, अमोनियम सल्फेट | nutrient=N 20.6% S 24%
potassium nitrate | 13:0:45 | nutrient=N 13% K2O 45%
mono potassium phosphate | 0:52:34, mkp | nutrient=P2O5 52% K2O 34%
mono ammonium phosphate | 12:61:0, map | nutrient=N 12% P2O5 61%
calcium nitrate | कैल्शियम नाइट्रेट | nutrient=N 15.5% Ca 19%
sulphur | sulfur, bentonite sulphur, सल्फर, गंधक | nutrient=S
micronutrient mixture | micronutrient, micro nutrient, sukshma poshak tatva, सूक्ष्म पोषक तत्व | nutrient=Zn Fe Mn B Cu Mo
nano urea | nano yuria, नैनो यूरिया | nutrient=N 4% (liquid)
nano dap | नैनो डीएपी | nutrient=N 8% P2O5 16% (liquid)
vermicompost | kechua khad, kenchua khad, केंचुआ खाद, वर्मीकम्पोस्ट | nutrient=organic
fym | farmyard manure, gobar khad, gobar ki khad, sadi gobar, गोबर खाद, गोबर की खाद | nutrient=organic
compost | compost khad, कम्पोस्ट | nutrient=organic
neem cake | neem khali, neem ki khali, नीम खली | nutrient=organic
green manure | hari khad, dhaincha, sunhemp, हरी खाद, ढैंचा | nutrient=organic
biofertilizer | jaivik khad, rhizobium, azotobacter, azospirillum, psb, kmb, mycorrhiza, जैव उर्वरक | nutrient=biological
jeevamrut | jivamrut, jeevamrit, jivamrit, जीवामृत | nutrient=natural farming input
"""

# canonical chemical | aliases incl. trade names | class
CHEMICALS = """
imidacloprid | imidachloprid, imidaclorprid, imidacloroprid, imidaclopride, imidakloprid, imedachlorprid, imidachlopride, imidachloropid, imida, confidor, confidor 17.8 sl | class=insecticide
thiamethoxam | thiomethoxam, thiamethoxum, actara | class=insecticide
acetamiprid | acetamapride, acetamaprid, pride | class=insecticide
dimethoate | daimethoate, daimithiyot, dimethoat, dimethoet, daimethoit, daimethoat, diamethoate, rogor | class=insecticide
acephate | aciphate, asataf, acefate | class=insecticide
fipronil | fiprnil, regent | class=insecticide
cartap hydrochloride | cartap, cartop hydrochloride, cartaphydrochloride, cartap hydrocloride, cartaf hydrochloride, cartap hydrochloried, caldan, padan, kartap | class=insecticide
emamectin benzoate | emamectin, emamectin benjoate, imamectin benzoate, proclaim, missile | class=insecticide
quinalphos | quinolphos, queenolfos, qunalphos, quinalphose, quinolfos, qunalphas, ekalux | class=insecticide
chlorpyriphos | chloropyriphos, chloropyrifos, chlorpyrifos, cloropyriphos, cloropayriphos, durmet, dursban | class=insecticide
indoxacarb | indoxacarb 14.5 sc, avaunt | class=insecticide
cypermethrin | cypermethrine, cypermetrin | class=insecticide
lambda cyhalothrin | lambda-cyhalothrin, lambdacyhalothrin, lamda cyhalothrin, karate | class=insecticide
chlorantraniliprole | chlorantraniloprole, coragen, ferterra, rynaxypyr | class=insecticide
flubendiamide | fame, takumi | class=insecticide
spinosad | tracer, spinosed | class=insecticide
spinetoram | delegate | class=insecticide
triazophos | trizophos, triazophose, troijofos, trizophose, triazofos | class=insecticide
profenofos | profenophos, profex, curacron | class=insecticide
malathion | malathian, melathion | class=insecticide
dichlorvos | ddvp, dichlorovas, dichlorovos, nuvan | class=insecticide
carbofuran | carbofuron, furadan, furadon | class=insecticide
phorate | phoret, foret, thimet | class=insecticide
monocrotophos | monocrotophas, monocil | class=insecticide
buprofezin | bufrozin, applaud | class=insecticide
pymetrozine | pymtrozine, chess | class=insecticide
flonicamid | ulala | class=insecticide
diafenthiuron | daiphenthuran, pegasus, polo | class=insecticide
spiromesifen | oberon | class=insecticide
thiodicarb | larvin | class=insecticide
novaluron | rimon | class=insecticide
bifenthrin | talstar | class=insecticide
deltamethrin | decis | class=insecticide
fenvalerate | fenvalrate | class=insecticide
carbaryl | carberyl, sevin | class=insecticide
methyl demeton | methyl demotion, metasystox, oxydemeton methyl | class=insecticide
phosalone | zolone | class=insecticide
triflumezopyrim | pexalon | class=insecticide
dinotefuran | dinotefuron, osheen, token | class=insecticide
thiacloprid | thiocloprid, alanto | class=insecticide
tolfenpyrad | keefun | class=insecticide
pyriproxyfen | pyriproxifen | class=insecticide
fenazaquin | magister | class=acaricide
propargite | omite | class=acaricide
dicofol | kelthane | class=acaricide
fenpyroximate | sedna | class=acaricide
azadirachtin | neem oil, neem tel, nimbecidine, neem based, neem pesticide | class=bio-insecticide
beauveria bassiana | beauveria | class=bio-insecticide
mancozeb | mencozeb, maincojeb, maincozeb, dithane m-45, indofil m-45, m-45 | class=fungicide
copper oxychloride | coperoxichloride, copper oxichloride, copperoxychloride, blitox, coc | class=fungicide
copper hydroxide | kocide | class=fungicide
carbendazim | bavistin, carbendazime, derosal | class=fungicide
hexaconazole | hexaconazol, contaf | class=fungicide
propiconazole | propiconazol, tilt | class=fungicide
tebuconazole | tebuconazol, folicur, folicure | class=fungicide
difenoconazole | difenaconazole, difenoconazale, difenacanazole, difenconyazol, score | class=fungicide
tricyclazole | tricyclozole, beam, baan | class=fungicide
azoxystrobin | amistar | class=fungicide
trifloxystrobin + tebuconazole | nativo | class=fungicide
thiophanate methyl | thiophinate mithyl, roko, topsin | class=fungicide
chlorothalonil | kavach | class=fungicide
propineb | antracol | class=fungicide
captan | captaf | class=fungicide
ziram | cuman | class=fungicide
zineb | dithane z-78 | class=fungicide
dodine | dodine 65 wp, syllit | class=fungicide
flusilazole | nustar | class=fungicide
metalaxyl | ridomil, metalaxyl-m | class=fungicide
dimethomorph | acrobat | class=fungicide
validamycin | sheathmar, validamycin 3 l | class=fungicide
isoprothiolane | fujione | class=fungicide
thifluzamide | pulsor | class=fungicide
sulphur wdg | wettable sulphur, wetteble sulphur, sulfex | class=fungicide
dinocap | karathane | class=fungicide
streptocycline | streptocyclin, plantomycin, streptomycin sulphate | class=bactericide
trichoderma | trichoderma viride, trichoderma harzianum, ट्राइकोडर्मा | class=bio-fungicide
pseudomonas fluorescens | pseudomonas | class=bio-fungicide
glyphosate | roundup, glycel | class=herbicide
pendimethalin | stomp | class=herbicide
atrazine | atrataf | class=herbicide
2,4-d | 2-4d, 2 4 d, 2,4 d | class=herbicide
metribuzin | sencor | class=herbicide
bispyribac sodium | nominee gold, bispyribac | class=herbicide
pretilachlor | rifit | class=herbicide
butachlor | machete | class=herbicide
sulfosulfuron | leader | class=herbicide
clodinafop | topik | class=herbicide
imazethapyr | pursuit, imizathyper | class=herbicide
paraquat | gramoxone | class=herbicide
endosulfan | thiodan, endosulphan | class=insecticide
methyl parathion | metacid, folidol | class=insecticide
"""

# Pesticides banned / withdrawn in India (CIB&RC / Ministry of Agriculture & FW orders, incl. the 2011
# Supreme Court ban on endosulfan and the Aug-2018 / 2020-23 notifications). Used as a safety guard.
BANNED = """
endosulfan | Banned (Supreme Court order 2011; Stockholm Convention)
methyl parathion | Banned (S.O. 3951(E), 8 Aug 2018)
phorate | Banned from 31 Dec 2020 (S.O. 3951(E), 2018)
triazophos | Banned from 31 Dec 2020 (S.O. 3951(E), 2018)
monocrotophos | Banned for use on vegetables; withdrawal notified (2023 order)
dichlorvos | Banned (S.O. 3951(E), 2018) - phased out 2020
phosphamidon | Banned (S.O. 3951(E), 2018)
trichlorfon | Banned (S.O. 3951(E), 2018)
thiometon | Banned (S.O. 3951(E), 2018)
fenthion | Banned (S.O. 3951(E), 2018)
alachlor | Banned (S.O. 3951(E), 2018)
benomyl | Banned (S.O. 3951(E), 2018)
carbaryl | Banned (S.O. 3951(E), 2018)
diazinon | Banned (S.O. 3951(E), 2018)
fenarimol | Banned (S.O. 3951(E), 2018)
linuron | Banned (S.O. 3951(E), 2018)
methoxy ethyl mercury chloride | Banned (S.O. 3951(E), 2018)
thiodan | Trade name of endosulfan - banned
"""

SEASONS = """
kharif | kharif season, kharif ki fasal, barsaat, barsat, monsoon, khareef, खरीफ, बरसात | months=Jun-Oct
rabi | rabi season, rabi ki fasal, sardi, thand, winter, रबी, सर्दी | months=Oct-Mar
zaid | jayad, zayad, jaid, garmi, summer, जायद, गर्मी | months=Mar-Jun
"""

INDIAN_STATES = """
uttar pradesh | up, u.p., uttar pradesh, उत्तर प्रदेश
rajasthan | राजस्थान
maharashtra | महाराष्ट्र
madhya pradesh | mp, m.p., मध्य प्रदेश
haryana | हरियाणा
punjab | पंजाब
gujarat | गुजरात
bihar | बिहार
tamil nadu | tamilnadu, tn, तमिलनाडु
karnataka | कर्नाटक
west bengal | wb, bengal, पश्चिम बंगाल
odisha | orissa, ओडिशा
andhra pradesh | ap, andhra, आंध्र प्रदेश
telangana | तेलंगाना
himachal pradesh | hp, हिमाचल प्रदेश
chhattisgarh | chattisgarh, छत्तीसगढ़
jammu and kashmir | j&k, jammu, kashmir, जम्मू और कश्मीर
jharkhand | jharkand, झारखंड
uttarakhand | uttaranchal, उत्तराखंड
kerala | केरल
assam | असम
delhi | दिल्ली
tripura | त्रिपुरा
meghalaya | मेघालय
manipur | मणिपुर
goa | गोवा
puducherry | pondicherry, पुडुचेरी
"""
