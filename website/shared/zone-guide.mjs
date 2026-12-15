// Browsing categories, never a claim of current animal placement.
export const zoneGuide=[
 {id:'tropical',name:'열대동물관',color:'#9975bd',emoji:'🦎',area_ids:['629022501'],animal_ids:['rock_hyrax','common_marmoset','ring_tailed_lemur','brazilian_porcupine','naked_mole_rat','squirrel_monkey','rabbit','bearded_dragon','leachianus_gecko','blue_tongued_skink','corn_snake','ball_python','pancake_tortoise','leopard_tortoise']},
 {id:'midget',name:'꼬마동물마을',color:'#ddb044',emoji:'🦔',area_ids:['1020822310'],animal_ids:['african_porcupine','meerkat','miniature_horse','small_clawed_otter']},
 {id:'monkey',name:'원숭이마을',color:'#d78d61',emoji:'🐒',area_ids:['629007077'],animal_ids:['japanese_macaque','silvery_gibbon','yellow_cheeked_gibbon','pig_tailed_macaque']},
 {id:'fierce',name:'맹수마을',color:'#bd6f7f',emoji:'🐻',area_ids:['629126221','629126222','629126223','629126224'],animal_ids:['black_backed_jackal','eurasian_lynx','red_fox','asiatic_black_bear','spotted_hyena','asian_elephant','puma']},
 {id:'herbivore',name:'초식동물마을',color:'#94a966',emoji:'🦙',area_ids:['629126184'],animal_ids:['alpaca','guanaco','donkey','red_kangaroo'],position_unverified:true},
 {id:'sea',name:'바다동물관',color:'#5b9da8',emoji:'🦭',area_ids:['629324591'],animal_ids:['eurasian_otter','south_american_fur_seal','spotted_seal']},
 {id:'waterfowl',name:'물새장',color:'#7f9dbd',emoji:'🦢',area_ids:['629022478'],animal_ids:['red_crowned_crane']}
];
export const guideForAnimal=id=>zoneGuide.find(z=>z.animal_ids.includes(id));
