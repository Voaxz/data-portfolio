# What junior data ads ask for

`scan.py` reads open ads from the public API of [freehire.me](https://freehire.me/docs/api) and counts how many mention each
skill. Only the counts are stored here, not the ads. An ad posted for several cities counts once, and internships are left
out for Europe.

How to read it: the filter for Turkey works on job titles and on at most one year of required experience; the one for Europe
uses the site's own "junior" label. Words are matched in Turkish, English, German and French, so ads in other languages are
counted mostly by tool names. Treat differences of a few points as noise.
