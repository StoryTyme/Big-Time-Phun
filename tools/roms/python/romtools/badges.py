"""The badges of the trophy case ("How Boffo are you?"): what they are, and which ones this computer has.

Each earned badge is a small file of its own in the settings folder (badges/<name>.txt, with the day it was earned), so the window, a run
and the host can all note one at the same moment. A badge is never worth an error: what can't be written down is left for the next time.

Some are noted where the thing happens (earn). The others are read from what is there (look): the collection, the paired devices.
The first 28 fill the case; the last shelf is a bonus. A computer with a full case wears the crown on the message boards.
Then there is a second page (MORE), with things to do more often (add, day): it sets jewels in the crown, and brings a look of its own."""
import csv
import os
import re
import time

from . import common as C
from .common import say

HOME = os.path.join(C.USER_DIR, 'badges')
SHELVES_2 = ['The big shelf', 'Spit and polish', 'Open house', 'Living Boffo']
CORE = 28                                    # so many fill the case; the rest is a bonus
SHELVES = ['Your collection', 'Sharp eyes', 'Your way', 'Together', 'For show-offs']
SECRET = ('kid', 'code')                     # what these are for is only told afterwards
RANKS = ((28, 'Totally Boffo'), (21, 'Very Boffo'), (14, 'Pretty Boffo'), (7, 'Kinda Boffo'), (1, 'A little Boffo'), (0, 'Not Boffo yet'))
RANKS_2 = ((28, 'Legendary Boffo'), (21, 'Royally Boffo'), (14, 'Seriously Boffo'), (7, 'Extra Boffo'), (0, 'Totally Boffo'))
DAYS = 7
TOLD = 'ROM_BADGES_TOLD'                     # set for the steps a run starts: the run itself tells what was earned
# the colours of the pictures, and the crown of a full case (11 by 11)
PALETTE = {'w': '#ffffff', 'y': '#ffd23f', 'o': '#ff8a1c', 'r': '#ff5470', 'g': '#7de84a', 'd': '#2f9d4a', 'b': '#3c7dff', 'c': '#4de8ff', 'p': '#ff8cf0',
           'v': '#9a5cff', 's': '#c9d2e8', 'm': '#7a83a8', 'n': '#a8683a', 't': '#ffd9a8', 'k': '#0b0415'}
CROWN = ('...........', 'y....y....y', 'yy..yyy..yy', 'yyyyyyyyyyy', 'yyryybyyryy', 'yyyyyyyyyyy', 'ooooooooooo', 'yyyyyyyyyyy', '...........')
JEWELS = ('.....c.....', 'y...yyy...y', 'yyvvyyyvvyy', 'yvvvvyvvvvy', 'yvvvvyvvvvy', 'yyyyyyyyyyy', 'ycyryyyrycy', 'yyyyyyyyyyy', '...........')   # when the second page is full too
# (its file, its name, how to earn it, its picture row by row)
BADGES = [
    ('first', 'First Boffo', 'Add a folder and press Make it Boffo!',
     '........... ..sssssss.. ..smmmmms.. ..sbbybbs.. ..sbyyybs.. ..syyyyys.. ..sbyyybs.. ..sbybybs.. ..sssssss.. ..s.s.s.s.. ...........'),
    ('ten', 'Ten of a Kind', 'Have 10 systems in your collection',
     '........... ....rrrrr.. ....rwwwr.. ....rrrrr.. ..bbbbbbb.. ..bwwwwwb.. ..bbbbbbb.. ggggggggg.. gwwwwwwwg.. ggggggggg.. ...........'),
    ('thousand', 'Four Figures', 'Have 1,000 games in your collection',
     '........... ......yyyy. .....yoooyy ......yyyy. .yyyy.oooo. yoooyyyyyy. .yyyy.oooo. .oooo.yyyy. .yyyy.oooo. ..oooo..... ...........'),
    ('regular', 'Regular', 'Use the tools on 7 different days',
     '........... .m..m..m... rrrrrrrrrr. rrrrrrrrrr. wwwwwwwwww. wmwmwmwmww. wwwwwwwwww. wmwmwwwggw. wwwwwwggww. wwwwwwwwww. ...........'),
    ('arcade', 'Insert Coin', 'Have an arcade game in your collection',
     '..rrrrrrr.. ..ryyyyyr.. ..vvvvvvv.. ..vcccccv.. ..vcwcccv.. ..vcccccv.. .vvrvvyvvv. .vvvvvvvvv. ..vvkykvv.. ..vvvvvvv.. ...........'),
    ('disc', 'Disc Jockey', 'Have a disc game in your collection',
     '........... ...sssss... ..swwcccs.. .swwsccpps. .swssssspp. .ccss.ssvv. .ccsssssvs. .sbbssvvws. ..sbbvvws.. ...sssss... ...........'),
    ('homebrew', 'Home Cooking', 'Add free homebrew (Collection tab)',
     '........... ...w..w.... ....w..w... ...w..w.... ........... .rrrrrrrrr. yrrrrrrrrry .rrrrrrrrr. .rrrrrrrrr. ..rrrrrrr.. ...........'),
    ('found', 'Found It!', 'Add a game that was on your missing list',
     '..ssss..... .sccwcs.... sccccwcs... scccccws... sccccccs... .sccccs.... ..ssssnn... ......nnn.. .......nnn. ........nn. ...........'),
    ('upgrade', 'Upgrade', 'Let a run swap in a better version of a game',
     '.....g..... ....ggg.... ...ggggg... ..ggggggg.. .ggggggggg. ....ggg.... ....ggg.... ....ddd.... ....ggg.... ....ddd.... ...........'),
    ('art', 'Picture Perfect', 'Have cover art for 500 games',
     '........... yyyyyyyyyyy ycccccccwyy yccccccwwwy yccgccccccy ycgggccgccy ygggggggggy ydddddddddy yyyyyyyyyyy ........... ...........'),
    ('remix', 'Remix', 'Have a ROM hack in your collection',
     '........... ..vvvv..p.. .v....vpp.. v......ppp. v.....pppp. ........... .vvvv.....p .vvv......p ..vv.....p. ..v.ppppp.. ...........'),
    ('rewind', 'Time Traveler', 'Take a run back with Rewind (Collection tab)',
     '........... .....o....o ....oo...oo ...ooo..ooo ..oyyo.oyyo .oyyyyoyyyy ..oyyo.oyyo ...ooo..ooo ....oo...oo .....o....o ...........'),
    ('cold', 'Brrr!', 'Pack games into cold storage (Add games tab)',
     '.....c..... .c..ccc..c. ..c..c..c.. ...c.c.c... .c..cwc..c. cccccwccccc .c..cwc..c. ...c.c.c... ..c..c..c.. .c..ccc..c. .....c.....'),
    ('plan', 'Look Before You Leap', 'Press Preview before you Make it Boffo!',
     '........... ........... ...wwwww... .wwwbbbwww. wwwbbkbbwww wwwbkkkbwww wwwbbkbbwww .wwwbbbwww. ...wwwww... ........... ...........'),
    ('rules', 'House Rules', 'Run with rules of your own (Rules tab)',
     '........... .tttttttt.. ttwwwwwwtt. .tgwmmmwt.. .tgwwwwwt.. .trwmmmwt.. .twwwwwwt.. .tgwmmmwt.. .tgwwwwwtt. ..tttttttt. ...........'),
    ('picky', 'Picky', 'Tick or untick a game in a list and save it',
     '........... ......dd... .....d.ggg. ....d..ggg. ...d.d..... ..d...d.... .rrr..rrr.. rrwrrrrwrr. rrrrrrrrrr. .rrr..rrr.. ...........'),
    ('top', 'Greatest Hits', 'Build a Top games set (Top games tab)',
     '.bb.....rr. ..bb...rr.. ...bb.rr... ....yyy.... ..yyoooyy.. ..yoowooy.. ..yooowoy.. ..yooowoy.. ..yyoooyy.. ....yyy.... ...........'),
    ('export', 'Pocket Rocket', 'Export your games to a device (Devices tab)',
     '.....r..... ....rrr.... ....www.... ...wwbww... ...wbcbw... ...wwbww... ..rwwwwwr.. .rr.www.rr. .r...o...r. ....oyo.... .....o.....'),
    ('handpicked', 'Handpicked', 'Choose the games for a saved device',
     '..sssssss.. ..sdddds... ..sdggdds.. ..sdgggds.. ..sddddds.. ..sssssss.. ..smssrss.. .smmmssrs.. ..smsssss.. ..sssssss.. ...........'),
    ('poster', 'Poster Child', 'Put up your own picture (the pencil on the poster)',
     '........... ....r...... nnnnnnnnnnn nvvvvvvvyvn nvvrrrvvvvn nvrtttrvvvn nvrkktrvvvn nvvtttvvvvn nvbbbbbvvvn nnnnnnnnnnn ...........'),
    ('update', 'Fresh Paint', 'Press Check for updates (top right)',
     '........... .......nn.. ......nnn.. .....nnn... ....ss..... ...sss..... ..ppps..... .pppp...... .ppp....... pp......... ...........'),
    ('host', 'Acting Boffo', 'Host your collection: press Act Boffo',
     '...ooooo... ..otttttoo. .otttttttt. .ttttttttt. kkkkkkkkkkk .kkwktkkwk. .tkkttttkk. .tttttttrt. ..ttrrrrt.. ...ttttt... ...........'),
    ('pair', 'Shake on It', 'Pair two computers (Servers tab)',
     '........... .yyyy...... yo..oy..... y...yyyy... y..yoyo.y.. yo.yoy..y.. .yyyy...y.. ...yo..oy.. ....yyyy... ........... ...........'),
    ('pull', 'Gimme!', 'Pull a game from a server (Servers tab)',
     '........... ....ccc.... ....ccc.... ....ccc.... ..ccccccc.. ...ccccc... ....ccc.... s....c....s s.........s sssssssssss ...........'),
    ('push', 'Here, Have This', 'Push a game to a server (Servers tab)',
     '..yy...yy.. .y..y.y..y. ..yyyyyyy.. rrrryyyrrrr rrrryyyrrrr ........... rrrryyyrrr. rrrryyyrrr. rrrryyyrrr. rrrryyyrrr. ...........'),
    ('board', 'Hello, Computer', 'Leave a message on a message board',
     'sssssssssss skkkkkkkkks skgkkkgkkks skkkkkkkkks skgkkkgkkks skkgggkkkks skkkkkkkkks sssssssssss ....mmm.... ..mmmmmmm.. ...........'),
    ('direct', 'Cupid', 'Send a direct message to one computer',
     '........yyy .rr..rr..yy rrwrrrrry.y rwrrrrrw... rrrrrrwr... .rrrrwrr... ..rrwrr.... ...wrr..... ..w.r...... yy......... yy.........'),
    ('twoway', 'Twice the Boffo', 'Have two computers host for each other',
     '.......b... .......bb.. .bbbbbbbbb. .bbbbbbbbbb .......bb.. ..r....b... .rr........ rrrrrrrrrr. .rrrrrrrrr. .rr........ ..r........'),
    ('perfect', 'Perfect Set', 'Miss nothing on a whole system',
     '........... ........... ..ccwwcc... .ccwwcccb.. cccccccccb. .bbcccbbb.. ..bbccbb... ...bbbb.... ....bb..... ........... ...........'),
    ('split', 'Lightning Round', 'Pull from several servers at the same time',
     '....yyyyy.. ...ywwyo... ...ywyo.... ..ywwyo.... ..ywyyyy... .ywwyyyo... ....ywyo... ...ywyo.... ...yyo..... ..yyo...... ..yo.......'),
    ('wifi', 'Look, No Cables', 'Export to a device over Wi-Fi',
     '........... ...ccccc... .cc.....cc. c..ccccc..c ..c.....c.. ....ccc.... ...c...c... .....w..... ....www.... .....w..... ...........'),
    ('globe', 'Globetrotter', 'Connect to a server outside your network',
     '....bbbb... ..bbggbbb.. .bggggbbgb. .bbgggbbgg. bbbbggbbbgb bbbbbgggbbb .bbbbggggb. .bbbbbggbb. ..bbbbgbb.. ....bbb.... ...........'),
    ('tenthousand', 'Five Figures', 'Have 10,000 games in your collection',
     '........... yyyyyyyyyyy y.yywyyyy.y y.yywyyyy.y .yyywyyyyy. ...yyyyy... ....yyy.... .....y..... ....ooo.... ..nnnnnnn.. ...........'),
    ('kid', 'The Kid Himself', 'Kid Chameleon is in your collection',
     '....ggg.... ..ggggggg.. .gggggwwwg. .ggggwwkwgg ggggggwwwgg gggggggggg. dgggggrrrrr dggdggg.... d.dd.dg.... dd...d..... ...........'),
    ('code', 'Up Up Down Down', 'You know the old code',
     '........... ....mmm.... ....mwm.... ....mmm.... .mmmmmmmmm. .mwmmkmmwm. .mmmmmmmmm. ....mmm.... ....mwm.... ....mmm.... ...........'),
]
# the second page. It shows once the first one is full; until then its badges are earned without a word
MORE = [
    ('quarter', 'Quarter Century', 'Have 25 systems in your collection',
     '...sssss... ..swwwwws.. .swwwwwwws. swbbwwbbbws swwwbwbwwws swwbwwbbwws swbwwwwwbws swbbbwbbwws .swwwwwwws. ..sssssss.. ...........'),
    ('hattrick', 'Hat Trick', 'Miss nothing on 3 systems',
     '........... ..vvvvvvv.. ..vvvvvvv.. ..vvvvvvv.. ..vvvvvvv.. ..rrrrrrr.. ..rrrrrrr.. vvvvvvvvvvv .vvvvvvvvv. ........... ...........'),
    ('muncher', 'Quarter Muncher', 'Have 100 arcade games',
     '........... .......yyy. ......yyyyy ......ooooo ......yyyyy .yyy..ooooo yyyyy.yyyyy ooooo.ooooo yyyyy.yyyyy ooooo.ooooo .ooo...ooo.'),
    ('spin', 'Spin Doctor', 'Have 100 disc games',
     '.....m..... ....mmm.... .sssswssss. scccswspppw .sssssssss. .bbbswsccc. .sssssssss. sgggswsyyyw .sssssssss. mmmmmmmmmmm ...........'),
    ('museum', 'Night at the Museum', 'Have cover art for 5,000 games',
     '.....y..... ....yyy.... ..ttttttt.. ttttttttttt .nnnnnnnnn. .tt.ttt.tt. .tt.ttt.tt. .tt.ttt.tt. .tt.ttt.tt. ttttttttttt nnnnnnnnnnn'),
    ('tour', 'World Tour', 'Have 100 games each from the USA, Europe, Japan',
     '........... ...mmmmm... ...m...m... nnnnnnnnnnn nwrwnnbbbnn nrrrnnbybnn nwrwnnbbbnn nnnnggnnnnn nnnnggnnnnn nnnnnnnnnnn ...........'),
    ('war', 'Console War', 'Have 500 Nintendo and 500 Sega games',
     's.........c ss.......cc .ss.....cc. ..ss...cc.. ...ss.cc... ....sscc... .r..cc.ss.b ..rcc...sb. ..rr...bb.. .n..r.b..n. n.........n'),
    ('gap', 'Gap Filler', 'Add 100 games that were missing',
     '....ggg.... ...ggggg... ....ggg.... ggggggggg.. gwggggggg.. gwgggggggg. gggggggdggg gggggggggg. ggg..gggg.. gg....ggd.. gdd..dddd..'),
    ('polish', 'Spit and Polish', 'Let runs swap in 50 better versions',
     '.......y... ..mmmmmyy.. .mssssyyyyy .mswwssyym. .mswwsssym. .msssssssm. .mrrrrrrrm. .mryyyyyrm. .mrrrrrrrm. .mmmmmmmmm. ..y.y.y.y..'),
    ('iceage', 'Ice Age', 'Pack 1,000 games into cold storage',
     '........... .ccccccccc. ccwwccccccb cwwmmmmmccb cwcmsssmccb cccmsssmccb cccmrrrmccb cccmrrrmccb cccmmmmmccb .bbbbbbbbb. ...........'),
    ('change', 'Quick Change', 'Use Chameleon and Original on 3 days each',
     '........... .....ggg... ...gggggg.. ..gggggwkg. .ggdggggggg gggggggggrr gg.gggggg.. g..gg..gg.. gg.dd..dd.. .gggnnnnnnn nnnnnnnn...'),
    ('nothing', 'Nothing to Do', 'Have 1,000 games and a run that changes none',
     '..ggg.ggg.. .gggggggg.. gg..gngg.gg g..ggngg..g ...g.nn.g.. .....nn.... ......nn... ......nn... .tttttnntt. ttttttttttt ccccccccccc'),
    ('measure', 'Measure Twice', 'Press Preview 25 times',
     '.......yyy. ......yyyyy .....yykyyy ....yyyyky. ...yykyyy.. ..yyyyky... .yykyyy.... yyyyky..... yyyyy...... .yyy....... ...........'),
    ('curator', 'The Curator', 'Tick or untick 100 games in lists',
     '........... ........... rr.......rr rrrr...rrrr rrwrrvrrwrr rrrrvvvrrrr rrwrrvrrwrr rrrr...rrrr rr.......rr ........... ...........'),
    ('house', 'Full House', 'Pair 3 computers with this one',
     '.....r..... ....rrr.nn. ...rrrrrnn. ..rrrrrrrr. .rrrrrrrrrr ..ttttttt.. ..tyytyyt.. ..tyytyyt.. ..ttttttt.. ..tttnntt.. ..tttnntt..'),
    ('hours', 'Open All Hours', 'Host on 30 different days',
     '...bbbbb... ..bwwkwwb.. .bwwwkwwwb. bwwwwkwwwwb bwwwwkwwwwb bwwwwkkkwwb bwwwwwwwwwb bwwwwwwwwwb .bwwwwwwwb. ..bwwwwwb.. ...bbbbb...'),
    ('santa', 'Secret Santa', 'Push 1,000 games',
     '........... ...wwwwww.. ...wwwwww.. ...rrrrrr.. ...rrrrrr.. ...rrrrrr.. ..rrrrrrr.. wwrrrrrrr.. wwrrrrrr... wwrrrrr.... ...........'),
    ('hungry', 'Big Appetite', 'Pull 1,000 games',
     '........... ..ooooooo.. .ootootooo. ooooooooooo ggggggggggg nnnnnnnnnnn nnnnnnnnnnn yyyryyyryyy ooooooooooo .ooooooooo. ...........'),
    ('cake', 'Piece of Cake', 'Pull a big game in pieces from several servers',
     '.....rr.... ....rrr.... ....wwww... ..wwwwwwww. pppppppppww tttttttttpp yyyyyyyyypp tttttttttpp yyyyyyyyypp ttttttttt.. ...........'),
    ('ring', 'Ringmaster', 'Be connected to 2 servers at once',
     '.....y..... .....yy.... ....rwr.... ...rrwrr... ..rrwwwrr.. .rrwwwwwrr. rrrwwwwwrrr .rrwwkwwrr. .rrwkkkwrr. .rrwkkkwrr. ...........'),
    ('flyer', 'Frequent Flyer', 'Use a server outside your network on 10 days',
     '........... ..........w .......wwww ....wwwwws. .wwwwwwssw. wwwwwssww.. ..wwsswww.. ...sswww... ...s.ww.... ...s..w.... ...........'),
    ('life', 'Boffo for Life', 'Use the tools on 100 different days',
     '........... .rrr...rrr. rrwrr.rrrrr rwrrrrrrrrr yyyyyyyyyyy ykykykykyky yyyyyyyyyyy ..rrrrrrr.. ...rrrrr... ....rrr.... .....r.....'),
    ('pockets', 'Deep Pockets', 'Have 5 saved devices (Devices tab)',
     '..sssssss.. ..sgggggs.. ..sgkggks.. ..sgggggs.. bbbbbbbbbbb bybybybybyb bbbbbbbbbbb bybbbbbbbyb bbybbbbbybb .bbybbbybb. ...bbybb...'),
    ('gold', 'Gold Record', 'Build Top games sets 3 times',
     'nnnnnnnnnnn n..yyyyy..n n.yyoooyy.n nyyoyyyoyyn nyoyyryyoyn nyoyrkryoyn nyoyyryyoyn nyyoyyyoyyn n.yyoooyy.n n..yyyyy..n nnnnnnnnnnn'),
    ('royal', 'Royal Meeting', 'Meet another crown on a message board',
     'y.y.y...... yyyyy...... yryby...... yyyyy...... ooooo...... ......y.y.y ......yyyyy ......ybyry ......yyyyy ......ooooo ...........'),
    ('early', 'Early Bird', 'Run between 5 and 8 in the morning on 5 days',
     '.....o..... .o..ooo..o. ..oyyyyyo.. ..yywyyyy.. .oyyyyyyyo. ooyykykyyoo .oyyyyyyyo. ..yykkkyy.. ..oyyyyyo.. .o..ooo..o. .....o.....'),
    ('owl', 'Night Owl', 'Run between midnight and 5 on 5 nights',
     '........... .n.......n. .nnnnnnnnn. .nyyynyyyn. .nykynykyn. .nyyyoyyyn. .nnntottnn. .nnttttttn. .nntntntnn. ..nntttnn.. ...oo.oo...'),
    ('postman', 'Special Delivery', 'Send a log along with a message',
     '........... ........... wwwwwwwwwww wswwwwwwwsw wwswwwwwsww wwwswwwswww wwwwsrswwww wwwwrrrwwww wwwwwrwwwww wwwwwwwwwww ...........'),
]
# a second bonus shelf: Vouch (vouch.py). It counts for no crown, no jewels and no rank, so nobody loses one
GUESTS = [
    ('back', "I've Got Your Back", 'Be allowed to vouch on a host (May vouch, there)',
     '........... .sssssssss. .sbbbbbbbs. .skkkkkkks. .skwkbkwks. .sbkbbbkbs. .sbbbbbbbs. ..sbbbbbs.. ...sbbbs... ....sss.... ...........'),
    ('friends', 'Best Friends', 'Two hosts that may each vouch at the other',
     '........... y.y.y.y.y.y yyyyy.yyyyy ttttt.ppppp tktkt.pkpkp ttttt.ppppp tkkkt.pkkkp .ttt...ppp. bbbbbrggggg bbbbb.ggggg ...........'),
    ('who', "Who's There?", 'Let a new computer in with Vouch (Servers tab)',
     '..mmmmmmm.. ..mnnnnnm.. ..mnyyynm.. ..mnykynm.. ..mnyyynm.. ..mnnnnnm.. ..mnnnnym.. ..mnnnnnm.. ..mnnnnnm.. .sssssssss. ...........'),
    ('fof', 'Friend of a Friend', 'Be let in yourself, with a code from Vouch',
     '........... ........... ttt.ttt.ttt ttt.ttt.ttt .t...t...t. rrrrgggbbbb rrr.ggg.bbb rrr.ggg.bbb r.r.g.g.b.b m.m.m.m.m.m ...........'),
    ('guests', 'Guest List', 'Let one in at 3 hosts with a single code',
     '....sss.... .nnnsssnnn. .nwwwwwwwn. .nwgwmmmwn. .nwwwwwwwn. .nwgwmmmwn. .nwwwwwwwn. .nwgwmmmwn. .nwwwwwwwn. .nnnnnnnnn. ...........'),
    ('bouncer', 'Bouncer', 'Say No to somebody at the door',
     '........... ...nnnnn... ...ttttt... ...kktkk... ...ttttt... ...trrrt... .mmmwwwmmm. mmmmwrwmmmm mmtttttttmm mmmmmmmmmmm ...........'),
    ('distance', 'Long Distance Relationship', 'Let one in at a host outside your own network',
     '........... .bbbbbbbbb. bbbbbbbbbbb bb..b.b..bb ...bbbbb... ..bwwwwwb.. .bbwrwrwbb. .bbwrrrwbb. bbbwwrwwbbb bbbbbbbbbbb ...........'),
]
WATCHED = [   # Boffo Will Watcho: a bonus, as nobody has to let him look to be Boffo
    ('behold', 'Behold!', 'Let Boffo Will Watcho take in a game by himself',
     '........... ........... .ggg...ggg. gdddg.gdddg gdkdg.gdkdg gdwdg.gdwdg gdddg.gdddg .ggg...ggg. ........... ........... ...........'),
    ('alleyes', "Somebody's Watching Me", 'Let Watcho take in 100 games',
     'ggg.ggg.ggg gkg.gkg.gkg gwg.gwg.gwg ggg.ggg.ggg ........... ..yyy.yyy.. ..yky.yky.. ..ywy.ywy.. ..yyy.yyy.. ........... ...........'),
    ('packrat', 'Pack Rat', 'Let Watcho add 10 games out of one archive',
     '........... .mm......mm mppm....mpp mppmmmmmmpp .mmmmmmmmm. .mmkmmmkmm. .mmmmmmmmm. ..mmmmmmm.. s..mmpmm..s .ssmmwmmss. ....mwm....'),
    ('thoughts', 'Second Thoughts', 'Put back something Watcho took (What he did...)',
     '........... ...o....... ..oo....... .oooooooo.. ooooooooooo .oooooooooo ..oo....ooo ...o....ooo ....ooooooo ....oooooo. ...........'),
    ('cleanplate', 'Clean Plate', 'Let Watcho bring the last game a system was missing',
     '........... s.s.....ss. s.s.sss.ss. sss.www.ss. .s.wwwww.s. .s.wwsww.s. .s.wwwww.s. .s..www..s. .s..sss..s. .s.......s. ...........'),
    ('parts', 'The Waiting Game', 'Let Watcho wait for every part of a download',
     'nnnnnnnnnnn .s.......s. .syyyyyyys. ..syyyyys.. ...syyys... ....sys.... ...s.y.s... ..s..y..s.. .s..yyy..s. .syyyyyyys. nnnnnnnnnnn'),
    ('night', 'Night Watch', 'Let Watcho take in a game between midnight and five',
     '..yyy....w. .yyy....... yyy...w.... yyy.......w yyy........ yyy..ggg... yyyygdddg.. .yyygdkdg.. ..yygdddgy. ....ggg.... ........w..'),
]
AT_THE_DOOR, HE_WATCHES = 'At the door', 'Boffo Will Watcho'
ABOUT = {b[0]: b for b in BADGES + GUESTS + WATCHED + MORE}
NAMES = {n: b[1] for n, b in ABOUT.items()}
ORDER, ORDER_2, DOOR, WATCH = [b[0] for b in BADGES], [b[0] for b in MORE], [b[0] for b in GUESTS], [b[0] for b in WATCHED]
SIDES = ((SHELVES[-1], ORDER[CORE:]), (AT_THE_DOOR, DOOR), (HE_WATCHES, WATCH))   # the bottom shelf of the first page, which turns
NINTENDO = {'NES', 'SNES', 'Nintendo 64', 'GameCube', 'Game Boy', 'Game Boy Color', 'Game Boy Advance', 'Nintendo DS', 'Nintendo 3DS', 'Virtual Boy', 'Pokemon Mini'}
SEGA = {'Mega Drive', 'Master System', 'Game Gear', 'SG-1000', 'Saturn', 'Dreamcast', 'Sega CD'}
NOT_GAMES = ('Cover Art', 'samples')
DISC = {'PlayStation', 'PlayStation 2', 'PlayStation Portable', 'Saturn', 'Dreamcast', 'TurboGrafx-CD', 'Sega CD', '3DO', 'Neo Geo CD', 'GameCube'}


# ------------------------------------------------------------------ having them
def _path(name):
    return os.path.join(HOME, name + '.txt')


def _note(name, text):
    """Makes a file once. True when it was not there yet."""
    try:
        C.mkdir(HOME)
        with open(_path(name), 'x', encoding='utf-8') as f:
            f.write(text)
        return True
    except OSError:   # (there already, or it can't be written)
        return False


def _lines(name):
    try:
        with open(_path(name), encoding='utf-8') as f:
            return f.read().split()
    except (OSError, UnicodeError):
        return []


def add(badge, n, need):
    """Counts something towards a badge of the second page."""
    if n > 0 and not os.path.exists(_path(badge)):
        try:
            C.mkdir(HOME)
            with open(_path('count ' + badge), 'a', encoding='utf-8') as f:   # (a line each time: several programs can count at once)
                f.write(f'{n}\n')
        except OSError:
            return
        if sum(int(x) for x in _lines('count ' + badge) if x.isdigit()) >= need:
            earn(badge)


def day(badge, need, kind=''):
    """Something was done today; that on so many different days earns the badge. True: often enough."""
    if os.path.exists(_path(badge)):
        return True
    f, today_ = f'days {badge}{kind}', time.strftime('%Y-%m-%d')
    had = _lines(f)
    if today_ not in had:
        try:
            C.mkdir(HOME)
            with open(_path(f), 'a', encoding='utf-8') as out:
                out.write(today_ + '\n')
        except OSError:
            return False
    if len(set(had) | {today_}) < need:
        return False
    if not kind:
        earn(badge)
    return True


def used(look):
    """The window opened in this look."""
    if look in ('Chameleon', 'Original') and all([day('change', 3, ' ' + n) if n == look else len(set(_lines('days change ' + n))) >= 3 for n in ('Chameleon', 'Original')]):
        earn('change')


def earn(*names):
    """Notes that these are earned. Returns those that are new."""
    if 'globe' in names:
        day('flyer', 10)
    return [n for n in names if n in NAMES and _note(n, time.strftime('%Y-%m-%d'))]


def earned():
    """{badge: the day it was earned, as 2026-12-27}, in the order of the case. Those of the second page once the first one is full."""
    try:
        there = set(os.listdir(HOME))
    except OSError:
        return {}
    out = {}
    for n in ORDER + DOOR + WATCH + (ORDER_2 if all(x + '.txt' in there for x in ORDER[:CORE]) else []):
        if n + '.txt' in there:
            try:
                with open(_path(n), encoding='utf-8') as f:
                    day = f.read(10)
            except (OSError, UnicodeError):
                day = ''
            out[n] = day if re.fullmatch(r'\d{4}-\d\d-\d\d', day) else ''
    return out


def count(have=None):
    """How many of the 28 that fill the case."""
    have = earned() if have is None else have
    return sum(n in have for n in ORDER[:CORE])


def count_2(have=None):
    have = earned() if have is None else have
    return sum(n in have for n in ORDER_2)


def full():
    """The case is complete: this computer wears the crown."""
    return count() == CORE


def level(have=None):
    """The crown: 0 none, 1 the first page is full, 2 with jewels: both pages are."""
    have = earned() if have is None else have
    return 0 if count(have) < CORE else 2 if count_2(have) == len(MORE) else 1


def rank(n, page=1):
    return next(name for least, name in (RANKS_2 if page == 2 else RANKS) if n >= least)


def today():
    """The tools are used today."""
    if os.path.exists(_path('life')):
        return
    _note('day ' + time.strftime('%Y-%m-%d'), '')
    try:
        n = sum(f.startswith('day ') for f in os.listdir(HOME))
        if n >= DAYS:
            earn('regular')
        if n >= 100:
            earn('life')
    except OSError:
        pass


# ------------------------------------------------------------------ what can be seen
def _names(folder):
    """(files, folders) in a folder, without the lists and reports of these tools."""
    files, folders = [], []
    try:
        with os.scandir(folder) as it:
            for e in it:
                if not e.name.startswith(('_', '.')):
                    (folders if e.is_dir() else files).append(e.name)
    except OSError:
        pass
    return files, folders


def _system(folder, arcade):
    """(the games, how many pictures) of one system's folder. An arcade game can be there for both emulators, and counts once."""
    files, folders = _names(folder)
    games, art = {os.path.splitext(f)[0].lower() for f in files}, 0
    if 'Cover Art' in folders:
        art += len(_names(os.path.join(folder, 'Cover Art'))[0])
    for f in folders:
        if f in NOT_GAMES:
            continue
        if arcade or f == 'Hacks':
            more, pictures = _system(os.path.join(folder, f), False)
            games |= more
            art += pictures
        else:
            games.add(f.lower())   # (a disc game in a folder of its own)
    return games, art


def _says(path, text):
    try:
        with open(path, encoding='utf-8-sig', errors='replace') as f:
            return any(text in line for line in f)
    except OSError:
        return False


def complete(target, folder):
    """Whether this system misses nothing, by its own history; None when that was never counted."""
    from .find_missing import progress
    try:
        p = progress(C.read_csv(os.path.join(target, folder, '_missing games history.csv')))
    except (OSError, ValueError, KeyError, csv.Error):
        return None
    return p[0] >= p[1] if p and p[1] else None


def _collection(target, need):
    out, systems, games, art, discs, whole, found, sides, regions = set(), 0, 0, 0, 0, 0, 0, [0, 0], [0, 0, 0]
    for name in _names(target)[1]:
        d = os.path.join(target, name)
        report = os.path.join(d, '_cleanup report.csv')
        if not os.path.exists(report):
            continue
        mine, pictures = _system(d, name == 'Arcade')
        if not mine:
            continue
        systems, games, art = systems + 1, games + len(mine), art + pictures
        if name == 'Arcade':
            out.add('arcade')
            if len(mine) >= 100:
                out.add('muncher')
        if name in DISC:
            out.add('disc')
            discs += len(mine)
        sides[0] += len(mine) if name in NINTENDO else 0
        sides[1] += len(mine) if name in SEGA else 0
        if 'tour' in need and min(regions) < 100 and name != 'Arcade':
            try:
                for r in C.read_csv(report):
                    if (r.get('Action') or '').startswith('kept'):
                        for i, w in enumerate(('USA', 'Europe', 'Japan')):
                            regions[i] += w in (r.get('Region') or '')
            except (OSError, ValueError, csv.Error):
                pass
        if _names(os.path.join(d, 'Hacks'))[0]:
            out.add('remix')
        if any(g.startswith('kid chameleon') for g in mine):
            out.add('kid')
        if 'homebrew' in need and 'homebrew' not in out and _says(report, 'free homebrew from '):
            out.add('homebrew')
        try:
            if need & {'found', 'gap'} and found < 100:
                found += len(C.read_csv(os.path.join(d, '_acquired games.csv')))
        except (OSError, ValueError):
            pass
        if need & {'perfect', 'hattrick'} and whole < 3:
            whole += bool(complete(target, name))
    out |= {n for n, ok in (('first', systems), ('ten', systems >= 10), ('thousand', games >= 1000), ('tenthousand', games >= 10000), ('art', art >= 500),
                             ('found', found), ('perfect', whole), ('quarter', systems >= 25), ('hattrick', whole >= 3), ('spin', discs >= 100), ('museum', art >= 5000),
                             ('tour', min(regions) >= 100), ('war', min(sides) >= 500), ('gap', found >= 100)) if ok}
    return out


def _paired():
    from . import remote as RM
    from . import twoway
    from .host import read_settings
    out, links = set(), twoway.links()
    n = len([d for d in read_settings()['Devices'] if d.get('Key')]) + len([r for r in RM.read_remotes() if r.get('ToolsHost') and r.get('Key')])
    if n:
        out.add('pair')
    if n - len(links) >= 3:   # (one that is paired both ways is one computer)
        out.add('house')
    if links:
        out.add('twoway')
    return out


def _replaced():
    from .swap import replaced_folder
    n = sum(len([f for f in files if f != '_when.json']) for _, _, files in os.walk(replaced_folder()))
    return {x for x, need in (('upgrade', 1), ('polish', 50)) if n >= need}


def _saved():
    from .export_roms import read_devices
    return {'pockets'} if len(read_devices()) >= 5 else set()


def look(target=None):
    """Earns what the collection, the paired devices and the replaced games show. Returns what is new."""
    need, out = {n for n in NAMES if not os.path.exists(_path(n))}, set()
    steps = [(('pair', 'twoway', 'house'), _paired), (('upgrade', 'polish'), _replaced), (('pockets',), _saved)]
    if target and os.path.isdir(target) and not C.is_drive_root(target):
        steps.append((('first', 'ten', 'thousand', 'tenthousand', 'arcade', 'disc', 'homebrew', 'found', 'art', 'remix', 'perfect', 'kid',
                       'quarter', 'hattrick', 'muncher', 'spin', 'museum', 'tour', 'war', 'gap'), lambda: _collection(target, need)))
    for names, step in steps:
        if need & set(names):
            try:
                out |= step()
            except (Exception, SystemExit):   # (a damaged list is told where it is used)
                pass
    return earn(*[n for n in NAMES if n in out])


# ------------------------------------------------------------------ a command
def after(a, code, own=True, changed=None):
    """What a command that went well earns by itself. own: not a step of a run. changed: whether it changed the collection, if that is known."""
    if code:
        return
    plan, run_ = getattr(a, 'plan', False) or getattr(a, 'mode', '') == 'plan', a.command in ('update', 'clean-roms', 'clean-discs', 'clean-arcade')
    if own and run_:
        hour = time.localtime().tm_hour
        if hour < 8:
            day('owl' if hour < 5 else 'early', 5)
        if plan:
            add('measure', 1, 25)
        elif changed is False and a.command == 'update' and not os.path.exists(_path('nothing')) and (os.path.exists(_path('thousand')) or 'thousand' in look(getattr(a, 'target', None))):
            earn('nothing')
    if plan:
        return earn('plan')
    if run_ and (
            any(v is True and k.startswith('drop_') for k, v in vars(a).items()) or
            getattr(a, 'region_order', None) and C.O.region_order != C.DEFAULT_REGION_ORDER):
        earn('rules')


def tell(before):
    """What was earned since, as the last lines of a run."""
    for n in earned():
        if n not in before:
            say(f'Badge earned: {NAMES[n]}! (How Boffo are you?)')
    if level(before) < level():
        say('Your trophy case is full: you wear the crown now, and there is a second page!' if level() == 1 else 'Both pages are full: your crown has jewels now, and the window a new look (Settings tab).')


def add_parser(sub):
    p = sub.add_parser('badges', help='How Boffo are you? The badges this computer has, and how to earn the others.')
    p.add_argument('--target', default=C.CURATED_ROOT, help='Your collection (default: ROM_TARGET).')
    p.set_defaults(func=run)
    return p


def run(a):
    look(a.target)
    have = earned()
    n = count(have)
    say(f'How Boffo are you? {rank(n)}: {n} of {CORE} badges.' + (' You wear the crown on every message board.' if n == CORE else ''))
    if n == CORE:
        say(f'The second page: {rank(count_2(have), 2)}, {count_2(have)} of {len(MORE)}.' + (' Your crown has jewels.' if level(have) == 2 else ''))
    shelves = [(s + (' (bonus)' if i * 7 >= CORE else ''), BADGES[i * 7:i * 7 + 7]) for i, s in enumerate(SHELVES)] + [(AT_THE_DOOR + ' (bonus)', GUESTS), (HE_WATCHES + ' (bonus)', WATCHED)]
    for shelf, badges in shelves + ([(s, MORE[i * 7:i * 7 + 7]) for i, s in enumerate(SHELVES_2)] if n == CORE else []):
        say(f'\n{shelf}')
        for name, title, how, _ in badges:
            hidden = name in SECRET and name not in have
            say(f"  [{'X' if name in have else ' '}] {'???' if hidden else title:<21} {'A secret.' if hidden else how}" + (f' ({have[name]})' if have.get(name) else ''))
    return 0
