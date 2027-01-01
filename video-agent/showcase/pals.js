// The one illogical character in each story. Drawn here, so no stock art or borrowed mascot is used.
const INK='#2B1B14';
const eye=(x,y,r=17)=>`<g class="eyes"><circle cx="${x}" cy="${y}" r="${r}" fill="${INK}"/><circle cx="${x+r*.35}" cy="${y-r*.35}" r="${r*.32}" fill="#fff"/></g>`;
const cheek=(x,y)=>`<ellipse cx="${x}" cy="${y}" rx="22" ry="13" fill="#FF8A80" opacity=".55"/>`;
window.PALS={
cow:`<g stroke="${INK}" stroke-width="8" stroke-linejoin="round" stroke-linecap="round">
 <ellipse cx="250" cy="532" rx="165" ry="18" fill="#000" opacity=".14" stroke="none"/>
 <path d="M150 430v80h46v-62M304 448v62h46v-80" fill="#fff"/><path d="M150 496h46v18h-46zM304 496h46v18h-46z" fill="${INK}"/>
 <ellipse cx="250" cy="385" rx="140" ry="105" fill="#fff"/><path d="M135 360c30-25 70-5 55 30-15 32-60 25-68 8zM318 420c5-35 55-42 62-14 4 22-16 44-38 52z" fill="${INK}" stroke="none"/>
 <g class="wave"><path d="M378 370c55-5 70 30 62 70" fill="none"/><ellipse cx="440" cy="455" rx="14" ry="22" fill="${INK}"/></g>
 <path d="M148 88c-40-10-48-45-40-70 14 30 38 36 66 36M352 88c40-10 48-45 40-70-14 30-38 36-66 36" fill="#F4D9A0"/>
 <path d="M128 128C70 108 40 130 34 160c36 22 78 18 106-6zM372 128c58-20 88 2 94 32-36 22-78 18-106-6z" fill="#fff"/>
 <rect x="118" y="55" width="264" height="270" rx="120" fill="#fff"/><path d="M262 58c60-2 108 38 116 104-30 26-84 8-96-26-10-28-28-46-20-78z" fill="${INK}" stroke="none"/>
 <ellipse cx="250" cy="268" rx="112" ry="70" fill="#FFB9B0"/><ellipse cx="208" cy="256" rx="14" ry="20" fill="${INK}" stroke="none"/><ellipse cx="292" cy="256" rx="14" ry="20" fill="${INK}" stroke="none"/><path d="M215 300q35 22 70 0" fill="none"/>
 ${eye(192,158,22)}${eye(308,158,22)}
 <path d="M222 338h56l10 44h-76z" fill="#FFC53D"/><circle cx="250" cy="390" r="9" fill="${INK}"/></g>`,
samosa:`<g stroke="${INK}" stroke-width="8" stroke-linejoin="round" stroke-linecap="round">
 <ellipse cx="250" cy="532" rx="165" ry="18" fill="#000" opacity=".14" stroke="none"/>
 <path d="M195 425v80M305 425v80" stroke-width="22"/><path d="M160 505h50v22h-60zM290 505h50l10 22h-60z" fill="#E4432F"/>
 <path d="M226 66q24-42 48 0l172 318q20 48-38 58-158 26-316 0-58-10-38-58z" fill="#E9A23B"/>
 <path d="M240 96L82 390q-6 18 12 24" fill="none" stroke="#FFD58A" stroke-width="14"/>
 <path d="M92 428q20-22 40 0t40 0 40 4 40 0 40 0 40-4 40 0 40 0" fill="none" stroke="#A8641A" stroke-width="7"/>
 <g fill="#A8641A" stroke="none" opacity=".6"><circle cx="170" cy="380" r="7"/><circle cx="345" cy="345" r="8"/><circle cx="300" cy="400" r="6"/><circle cx="208" cy="150" r="5"/></g>
 <path d="M168 176q82-22 164 0l14 38q-96-22-192 0z" fill="#E4432F"/><path d="M200 182q50-8 96 0" fill="none" stroke="#fff" stroke-width="7"/>
 ${eye(206,262,21)}${eye(294,262,21)}${cheek(168,300)}${cheek(332,300)}<path d="M214 308q36 40 72 0z" fill="${INK}"/>
 <g class="wave"><path d="M104 330q-60 0-62-70" fill="none" stroke-width="18"/><path d="M8 258h70" stroke-width="14"/><rect x="-4" y="230" width="22" height="56" rx="8" fill="#555"/><rect x="66" y="230" width="22" height="56" rx="8" fill="#555"/></g>
 <path d="M396 330q52 6 58-42" fill="none" stroke-width="18"/></g>`,
monkey:`<g stroke="${INK}" stroke-width="8" stroke-linejoin="round" stroke-linecap="round">
 <ellipse cx="250" cy="532" rx="165" ry="18" fill="#000" opacity=".14" stroke="none"/>
 <g class="wave"><path d="M345 450c90 30 130-50 90-100-34-40-80-4-52 24" fill="none" stroke="#8A5534" stroke-width="30"/></g>
 <path d="M190 450v62M310 450v62" stroke="#8A5534" stroke-width="44"/><ellipse cx="180" cy="515" rx="44" ry="20" fill="#E8BD92"/><ellipse cx="320" cy="515" rx="44" ry="20" fill="#E8BD92"/>
 <ellipse cx="250" cy="385" rx="108" ry="105" fill="#8A5534"/><ellipse cx="250" cy="405" rx="66" ry="70" fill="#E8BD92" stroke="none"/>
 <circle cx="108" cy="190" r="56" fill="#8A5534"/><circle cx="108" cy="190" r="29" fill="#E8BD92" stroke="none"/><circle cx="392" cy="190" r="56" fill="#8A5534"/><circle cx="392" cy="190" r="29" fill="#E8BD92" stroke="none"/>
 <circle cx="250" cy="182" r="138" fill="#8A5534"/><path d="M250 118c-36-46-112-14-102 52 2 18-20 36-20 66 0 52 54 72 122 72s122-20 122-72c0-30-22-48-20-66 10-66-66-98-102-52z" fill="#E8BD92"/>
 <path d="M222 52q18-34 30-6 20-24 30 4" fill="#8A5534"/>
 ${eye(203,176,21)}${eye(297,176,21)}${cheek(168,226)}${cheek(332,226)}<path d="M234 222q16 10 32 0M200 252q50 46 100 0" fill="none"/>
 <g><path d="M356 392v-22h52v22" fill="none"/><rect x="328" y="390" width="108" height="86" rx="14" fill="#E4432F"/><path d="M356 390v86M408 390v86" stroke="#fff" stroke-width="7"/></g>
 <path d="M160 360q-20 70 40 84" fill="none" stroke="#8A5534" stroke-width="36"/><path d="M340 360q30 30 40 32" fill="none" stroke="#8A5534" stroke-width="36"/></g>`};
