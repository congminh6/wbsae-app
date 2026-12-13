Albania example for wbsae-app: real boundaries, simulated households
===================================================================

Boundaries and municipal population totals are real; every household record is SIMULATED. The
welfare levels, poverty rates and maps you get from these files say nothing about poverty in
Albania. Use them to learn the app.

Files
-----
municipalities.shp (+ .shx .dbf .prj .cpg)  61 municipalities (2015 reform). Id column HID.
municipalities.zip                          the same shapefile in one zip.
counties.shp                                12 counties (qark). Id column county_id = 1CC (= HID // 100).
municipalities.csv                          lookup: HID, county, county_name, municipality, pop2011.
census.csv      72,171 households: a 1-in-10 sample of a simulated full population of
                721,730 households (2,798,423 people). expwt = expansion weight (about 10).
survey.csv      5,752 households in 719 enumeration areas (psu), 8 per area, strata = county x
                urban/rural, with design weights (weight). Covers 60 of the 61 municipalities; the others
                are predicted from the census alone (hatched on the maps).
albania_settings.yml   settings that run on these files (Load settings in the app).

Codes
-----
county  1-12 in the ISO 3166-2:AL order (1 Berat, 2 Diber, 3 Durres, 4 Elbasan, 5 Fier,
        6 Gjirokaster, 7 Korce, 8 Kukes, 9 Lezhe, 10 Shkoder, 11 Tirane, 12 Vlore).
HID     municipality code 1CCMM: 1, county CC, number within county MM (e.g. 11104 = Tirane).
        Aggregation levels: 0 = municipality, 2 = county (1CC, e.g. 111 = Tirane county), 4 = national.
        The survey is representative by county (the settings mark county as the survey-representative
        level): the results open with the model against the survey's own county estimates.
        Codes have the same length everywhere, so that the levels mean the same thing.

Variables (household level; the same in both files unless noted)
---------
pcexp       consumption per person per month, lek (survey only). lnpcexp = log(pcexp).
hhsize      household size. children (0-14), elderly (65+), sh_child = children / hhsize.
head_age, head_female, head_educ (1 primary or less, 2 basic, 3 secondary, 4 university),
            with dummies educ_basic, educ_sec, educ_univ.
n_employed  employed members. rooms, rooms_pc = rooms per person.
water_in    piped water in the dwelling. toilet: flush toilet inside. car, washer, computer.
urban       1 = urban enumeration area. ea: enumeration area code (psu in the survey).

Built-in issue to find: `computer` is more common in the survey than in the census (the survey is
a year later and counts tablets). The comparison in step 2 flags it; leave it out of the model.
By county, a few other variables may also be flagged: with 14 variables x 12 counties, about 1 in 100
comparisons crosses the 1% threshold by chance. Look at the size of the difference before acting.

Poverty line: 4,891 lek per person per month; about 14% of the simulated population is below it.

Population note: the source gives Sarande the same 2011 population as Finiq (7,284), which looks like
an error; Sarande was set to the remainder of the 2011 national total (2,800,138), 24,957 people.

Boundaries: Global Map Albania (version 2), municipalities, polbnda_alb. Geometry simplified for fast
maps, keeping shared borders.

To try
------
In the app: Load settings, give the full path of albania_settings.yml, Load file; then
Check data readiness (step 5) and Run (step 6). Or set the files up yourself: welfare lnpcexp
(tick "in logs" in step 2), area HID, household id hhid, survey weight weight, household size
hhsize, survey clusters psu, census expansion weight expwt, boundaries municipalities.shp with id HID at level 0.

Separate models by county (as the Lao poverty map): in step 1 choose county under Model groups; in step 2
write the groups, e.g. "north: 101, 102, 103, 104", "centre: 105, 106, 107, 108", "south: 109, 110, 111, 112".
A single county has only 3 to 7 municipalities, too few to estimate the area effects: the readiness check
says which ones and asks to pool them.
