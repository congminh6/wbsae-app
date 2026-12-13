Example data for wbsae-app (simulated)
=====================================

survey.csv      2,800 households in 280 areas (10 per area), with survey weights.
                Y = log welfare per person (tick "in logs" in step 2), E_Y = welfare in levels.
census.csv      about 20,000 households in all 400 areas. No welfare.
areas.shp       boundaries of the 400 areas (with .shx, .dbf, .prj). Id column HID (= area code).
areas.zip       the same shapefile in one zip, which the app also reads.
regions.shp     boundaries of the 40 regions. Id column region (= the area code without its last
                two digits, i.e. aggregation level 2).
areas.geojson   the area boundaries as GeoJSON.
example_settings.yml   settings that run on these files (Load settings in the app).

Area codes: 1RRAA, region RR (01-40), area AA (01-10). Aggregation levels: 0 = area, 2 = region,
4 = national. The survey is representative by region (the survey-representative level in the settings).
Covariates: educ (years), elec (0/1), rooms, hhsize, urban (0/1), roof (1-4, categorical),
water (0/1). `water` is defined differently in the survey and the census on purpose: the
survey-census comparison in step 2 flags it.

To try:
1. In the app: Load settings, give the full path of example_settings.yml, Load file.
2. Step 5: Check data readiness, then Run (step 6).
Or set the files yourself in steps 1-2: welfare Y, area HID, id hhid, weight weights,
household size hhsize, covariates educ elec rooms hhsize urban; boundary areas.shp with id HID
at level 0 (or regions.shp with id region at level 2).
