//census 2015 
//LAO povmap data prep - census
clear all


*global datain "C:\Users\wb495589\OneDrive - WBG\Lao PDR\Poverty map\Working folder\Full census"
global datain \\wbgfscifs01\GPWG-GMD\Datalib\Minh\lao\

*global dataout "C:\Users\wb495589\OneDrive - WBG\Lao PDR\Poverty map\Tanida Working folder"

global dataout \\wbgfscifs01\GPWG-GMD\Datalib\Minh\lao\

cap log close
set more off
log using "$dataout\census2015_prep.txt", text replace

*note: Questions (Q*) are from Census. Variables here are just temp, based on survey.
/*Demographic Variables*/

use "$datain\PHC2015PersonData.dta", clear

//this is the individual level data - part 1: information on household members

//geographic information
//it is important to identify the geographic variables: tinh, huyen, xa, diaban
//so that the contents of those variables are the same with VHLSS2018 or we need to ensure how to remap those tinh, huyen, xa, diaban from VHLSS2018 to Census2019.
//thon, xom, ban, to dan pho: is not available in VHLSS2018. Keep this variable for later use.

//drop if members are other, not in HH. then create hhsize

//String IDs
tostring province, gen(province_s)
tostring district, gen(district_s)
tostring village, gen(village_s)

replace province_s="0"+province_s if province<=9

replace district_s="0"+district_s if district<=9

replace village_s="00"+village_s if village<=9
replace village_s="0"+village_s if village>=10 & village<=99 

//check unique data - all data are unique, create a new pid
//province district village ea1 household

bys province district village ea1 household: gen pid = _n
ren person_id oldperson_id
ren pid person_id

drop if q3_relationship==8 | q3_relationship==9 |q3_relationship==0
*keep if q7a_citizenship==1
bys province district village ea1 household (person_id): gen hhsize = _N

//ethnicity - in Census - based on each person
//depending on whether we can have other 3 major groups as well. if not Kinh and others.
/*
//Major ethnicity: Lao	01; Khmou	09; Hmong 41; 
gen ethnicity1 = 0
replace ethnicity1 = q8_ethnic==1 if q8_ethnic~=.
gen ethnicity2 = 0
replace ethnicity2 = q8_ethnic==9 if q8_ethnic~=.
gen ethnicity3 = 0
replace ethnicity3 = q8_ethnic==41 if q8_ethnic~=.
gen ethnicity_rest = 0
replace ethnicity_rest = q8_ethnic~=1 & q8_ethnic~=9 & q8_ethnic~=41 if q8_ethnic~=.
*/

gen ethnicity1 = 0
replace ethnicity1 = inrange(q8_ethnic, 1,8)
gen ethnicity2 = 0
replace ethnicity2 = inrange(q8_ethnic, 9,40)
gen ethnicity3 = 0
replace ethnicity3 = inrange(q8_ethnic, 41,42)
gen ethnicity4 = 0
replace ethnicity4 = inrange(q8_ethnic, 43,49)
gen ethnicity_rest = 0
replace ethnicity_rest = inrange(q8_ethnic, 50,51)

//religion (census has yes/no only), then name of regilion - Q7
gen buddhist = 0
replace buddhist = 1 if q9_religion==1

gen noreligion = 0
replace noreligion =1 if q9_religion==6

//urban/rural -identification form
*gen urban = .
*gen urban = 0
*replace urban =1 if ttnt==1
//needs to check if we have the popsize classification

//gender - Q3
gen male = q4_sex==1
gen female = q4_sex==2

//age - Q5
gen age = q5_age

//Create age groups
g age0t6 = 0
replace age0t6 = 1 if age > 0 & age<7

g age1t14 = 0
replace age1t14 = 1 if age<15

g age15t24 = 0
replace age15t24 = 1 if age<25 & age>14

g age25t64 = 0
replace age25t64 = 1 if age<65 & age>24

g age65pl = 0
replace age65pl = 1 if age>64

//household head - Q2
gen head = 0
replace head = 1 if q3_relationship==1
tab head

*check to see if each HH has one head.
bys province district village ea1 household: egen x = sum(head)
ta x
drop x

//Dependency Ratio
gen ch14 = age<=14
gen ad14 = age>14 & age~=.
gen eld = age>=65 & age~=.
gen adult1564 = age>=15 & age<=64
egen depmem = rowtotal(ch14 eld),m
bys province district village ea1 household (person_id): egen adult1564s = sum(adult1564)
bys province district village ea1 household (person_id): egen depmems = sum(depmem)
gen depratio = depmems/adult1564s
la var depratio "Dependency ratio"
replace depratio = 0 if depratio==.

//married - Q20
gen married = 0
replace married = 1 if q6_marital==2
gen seperated = 0 //seperated/divorced
replace seperated = 1 if q6_marital==3 
gen widowed = 0
replace widowed = 1 if q6_marital==4
gen single = 0
replace single = 1 if q6_marital==1

/*Check the consistency of age and marital status*/
*sum age if marstat>1&marstat!=. 
/*Youngest==13*/

//attending school - Q14 (options 1)
gen school = 0
replace school = 1 if q19_attended_school==2
gen t1 = 0
replace t1 = 1 if (school == 1) & age>=6 & age<=18
gen child6_18 = age>=6 & age<=18
bys province district village ea1 household (person_id): egen n_inschool = sum(t1)
bys province district village ea1 household (person_id): egen n_child6_18 = sum(child6_18)
gen linschool_share = n_inschool/n_child6_18
replace linschool_share = 0 if linschool_share==.
la var linschool_share "Children in school share ages 6-18 in HH"
drop t1

//completed level of education - Q16
gen pri_com = 0 //primary
replace pri_com = 1 if inlist(q20_highest_education, 15, 16,21,22,23)

gen lsec_com = 0 //lower secondary 
replace lsec_com = 1 if inlist(q20_highest_education, 24,32,33)

gen usec_com = 0 //upper secondary & vocational 
replace usec_com = 1 if inlist(q20_highest_education, 34, 41,42,43)

gen unihi_com = 0 //college and uni and above
*replace unihi_com = 1 if c16>=7 & c16<=10
* move college to the vocational categories
replace unihi_com = 1 if inlist(q20_highest_education, 44, 45,46)

gen vocedu = . //vocational edu /college
//replace vocedu = 1 if q20_highest_education>=41 & q20_highest_education<=43

gen lsec_abv = 0 //lower secondary or THCS and above
replace lsec_abv = 1 if q20_highest_education>=24 & q20_highest_education<=46

gen usec_abv = 0 //upper secondary or THPT and above
replace usec_abv = 1 if q20_highest_education>=34 & q20_highest_education<=46

la var pri_com "Primary completion"
la var lsec_com "lower secondary completion"
la var usec_com "upper secondary completion"
la var lsec_abv "lower secondary and above completion"
la var usec_abv "upper secondary and above completion"
la var unihi_com "University and higher completion"
la var vocedu "Vocational education"

//Count number of member with such education level - lsec_abv in each HH
gen t1 = 0
replace t1 = 1 if (lsec_abv == 1) & age>=15 & age<=64
bys province district village ea1 household (person_id): egen n_lsec_abv = sum(t1)
gen lsecedu_share = n_lsec_abv/adult1564s
replace lsecedu_share = 0 if lsecedu_share==.
la var lsecedu_share "Education share - lower secondary and above - 15-64"
drop t1

//Count number of member with such education level - usec_abv in each HH
gen t1 = .
replace t1 = 1 if (usec_abv== 1) & age>=15 & age<=64
bys province district village ea1 household (person_id): egen n_usec_above = sum(t1)
gen usecedu_share = n_usec_above/adult1564s
replace usecedu_share = 0 if usecedu_share==.
la var n_usec_above "Education share - upper sec and above - 15-64"
drop t1	

//read and write - Q18
gen literacy = 0
replace literacy = 1 if q18_can_read_write==1 | q18_can_read_write==2

gen t1 = .
replace t1 = 1 if (literacy== 1) & age>=15 & age<=64
bys province district village ea1 household (person_id): egen t2 = sum(t1)
gen literacy_share = t2/adult1564s
replace literacy_share = 0 if literacy_share==.
drop t1	t2
la var literacy_share "Read and write share among adults 15-64"
	
//everattd - ever attended school - Q14 (options 1 and 2) in each HH
gen everattd = 0
replace everattd = 1 if q19_attended_school==2|q19_attended_school==3
replace everattd = 1 if q20_highest_education>=11 & q20_highest_education<=46 & everattd==0

gen t1 = .
replace t1 = 1 if (everattd== 1) & age>=15 & age<=64
bys province district village ea1 household (person_id): egen t2 = sum(t1)
gen evereduc_share = t2/adult1564s
replace evereduc_share = 0 if evereduc_share==.
la var evereduc_share "Ever educated among adults 15-64"
drop t1	t2

//disability - Q13 from (a to f) create 7 variables
//Census disability might be useful at the aggregated level.
//variable = 1 if very difficult/unable (options 3 and 4), 0 otherwise (options 1 and 2); missing is 0.
gen dis_seeing = 0
replace dis_seeing = 1 if q11_seeing==3|q11_seeing==4
gen dis_hearing = 0
replace dis_hearing = 1 if q12_hearing==3|q12_hearing==4
gen dis_walking = 0
replace dis_walking = 1 if q13_walking==3|q13_walking==4
gen dis_remember = 0
replace dis_remember = 1 if q14_remember==3|q14_remember==4
gen dis_selfcare = 0
replace dis_selfcare = 1 if q15_washing==3|q15_washing==4
gen dis_comm = 0
replace dis_comm = 1 if q16_communicating==3|q16_communicating==4

//employment: survey last 12 months, census last 7 days - will not be comparable for this. Q23
//However, census employment info can be used to indicate labor/job market in the area.
gen employed = 0
replace employed = 1 if q24_main_activity>=1 & q24_main_activity<=7

gen selfemployed = 0
replace selfemployed = 1 if q24_main_activity==5

gen employee = 0 
replace employee = 1 if q24_main_activity>=1 & q24_main_activity<=3
replace employee = 1 if q24_main_activity==7

gen employer = 0
replace employer = 1 if q24_main_activity==4

//redo this to ensure age group 15-65
gen employedx = employed
replace employedx = 0 if age<15 | age>65

gen selfemployedx = selfemployed
replace selfemployedx = 0 if age<15 | age>65

gen employeex = employee
replace employeex = 0 if age<15 | age>65

gen employerx = employer
replace employerx = 0 if age<15 | age>65

bys province district village ea1 household (person_id): egen employed_count = sum(employedx)
bys province district village ea1 household (person_id): egen selfemployed_count = sum(selfemployedx)
bys province district village ea1 household (person_id): egen employee_count = sum(employeex)
bys province district village ea1 household (person_id): egen employer_count = sum(employerx)

drop employedx selfemployedx employeex employerx
gen age15more = age>=15 & age<=65
bys province district village ea1 household (person_id): egen age15sum = sum(age15more)
gen employed_share = employed_count/age15sum
gen employee_share = employee_count/age15sum
gen employer_share = employer_count/age15sum	
gen selfemployed_share = selfemployed_count/age15sum

replace employed_share = 0 if employed_share==.
replace employee_share = 0 if employee_share==.
replace employer_share = 0 if employer_share==.
replace selfemployed_share = 0 if selfemployed_share==.

gen industrycat4_1 = . //4 categories 
/*
replace industrycat4_1 = 1 if c27c >= 111 & c27c <= 323
replace industrycat4_1 = 2 if c27c >= 510 & c27c <= 4390
replace industrycat4_1 = 3 if c27c >= 4511 & c27c <= 9900
*/

/*
*******industry, service, and agriculture******************
"Agri"                 (C27C >= 111 & C27C <= 323)
"Industry"           (C27C   >= 510 & C27C  <= 4390)
"Services"           (C27C   >= 4511 & C27C  <= 9900) 
*/

gen work_agri = 0 if age>=15 & age<=64
replace work_agri = 1 if industrycat4_1==1 & (age>=15 & age<=64)

gen work_ind = 0 if age>=15 & age<=64
replace work_ind = 1 if industrycat4_1==2 & (age>=15 & age<=64)

gen work_ser = 0 if age>=15 & age<=64
replace work_ser = 1 if industrycat4_1==3 & (age>=15 & age<=64)

gen work_other = 0 if age>=15 & age<=64
replace work_other = 1 if industrycat4_1==4 & (age>=15 & age<=64)

bys province district village ea1 household (person_id): egen work_agri_count = sum(work_agri)
bys province district village ea1 household (person_id): egen work_ind_count = sum(work_ind)
bys province district village ea1 household (person_id): egen work_ser_count = sum(work_ser)
bys province district village ea1 household (person_id): egen work_other_count = sum(work_other)

*bys province district village ea1 household (person_id): egen selfemployed_count = sum(selfemployed)
*bys province district village ea1 household (person_id): egen employee_count = sum(employee)
*bys province district village ea1 household (person_id): egen employer_count = sum(employer)

cap drop age15more age15sum
gen age15more = age>=15 & age<=64
bys province district village ea1 household (person_id): egen age15sum = sum(age15more)
gen work_agri_share = work_agri_count/age15sum
replace work_agri_share = 0 if work_agri_share==.

gen work_ind_share = work_ind_count/age15sum
replace work_ind_share = 0 if work_ind_share==.

gen work_ser_share = work_ser_count/age15sum
replace work_ser_share = 0 if work_ser_share==.

gen work_other_share = work_other_count/age15sum
replace work_other_share = 0 if work_other_share==.

gen WEIGHT = hhsize
//hhszwt

save "$dataout\census_ind", replace 
*-------------------------------------------------------------------------------

//HEAD information
use "$dataout\census_ind", clear
keep if head==1
local vhead age male female  ethnicity1 ethnicity2 ethnicity3 ethnicity4 ethnicity_rest buddhist noreligion age1t14 age15t24 age25t64 age65pl married widowed seperated single literacy everattd pri_com lsec_com usec_com unihi_com vocedu lsec_abv usec_abv  dis_seeing dis_hearing dis_walking dis_remember dis_selfcare dis_comm employed selfemployed employee employer work_agri work_ind work_ser

keep province district village ea1 household `vhead'
isid province district village ea1 household
//drop 1 hh
*duplicates drop hid, force
rename * *_head

*ren hhid_head hhid 
ren province_head province 
ren district_head district 
ren village_head village 
ren ea1_head ea1 
ren household_head household 

foreach var of varlist *_head {
	la var `var' "`=substr("`var'",1,`=length("`var'")-5')' of HH head" 
}
tempfile headdata
save `headdata', replace

//HH level count/sum mean max
use "$dataout\census_ind", clear
local vhhlevel  male female ethnicity1 ethnicity2 ethnicity3 ethnicity4 ethnicity_rest buddhist noreligion age1t14 age15t24 age25t64 age65pl married widowed seperated single literacy everattd pri_com lsec_com usec_com unihi_com vocedu lsec_abv usec_abv dis_seeing dis_hearing dis_walking dis_remember dis_selfcare dis_comm employed selfemployed employee employer work_agri work_ind work_ser

loc types sm mn mx
	
///create 3 versions of all vars
foreach j of varlist `vhhlevel' {
	foreach i of loc types {
		g `j'_`i' = `j'
	}
}

//Save at HH level
loc sumvars *_sm
loc meanvars *_mn
loc maxvars *_mx
tempfile datacol mixeddata
save `datacol', replace

collapse (sum) `sumvars' (max) `maxvars' , by(province district village ea1 household)
foreach var of varlist *_sm {
	la var `var' "Sum of `=substr("`var'",1,`=length("`var'")-4')' at HH level"	
}

foreach var of varlist *_mx {
	la var `var' "At least 1 of `=substr("`var'",1,`=length("`var'")-4')' at HH level"		
}
ren *_mx *_yn
save `mixeddata', replace

use `datacol', clear
collapse (mean) `meanvars', by(province district village ea1 household)
foreach var of varlist *_mn {	
	la var `var' "Mean of `=substr("`var'",1,`=length("`var'")-5')' at HH level"	
}

merge 1:1 province district village ea1 household using `mixeddata'
ta _merge
drop _merge
save `mixeddata', replace

//Combine data
use "$dataout\census_ind", clear
bys province district village ea1 household (person_id): gen keep = _n==1
keep if keep==1 //keep only one observation per HH
drop keep

//already HH level
keep province district village ea1 household hhsize WEIGHT depratio lsecedu_share usecedu_share evereduc_share literacy_share linschool_share employed_share employee_share employer_share selfemployed_share work_agri_share work_ind_share work_ser_share province_s district_s village_s

merge 1:1 province district village ea1 household using `headdata'
ta _merge
keep if _merge==3
drop _merge

merge 1:1 province district village ea1 household using `mixeddata'
ta _merge
keep if _merge==3
drop _merge

save "$dataout\census_hh", replace

//HH level data only - part 3 data

use "$datain\PHC2015HouseholdData.dta", clear
isid province district village ea1 household
merge 1:1 province district village ea1 household using "$dataout\census_hh", keepus(WEIGHT province_s district_s village_s)
drop if _m==2
drop _m

/*
//String IDs
tostring tinh, gen(province_s)
tostring huyen, gen(district_s)
tostring xa, gen(commune_s)
tostring diaban, gen(ea_s)
tostring hoso, gen(household_s)

replace province_s="0"+province_s if tinh<10

replace district_s="00"+district_s if huyen<10
replace district_s="0"+district_s if huyen>=10 & huyen<100

replace commune_s="0000"+commune_s if xa<10
replace commune_s="000"+commune_s if xa>=10 & xa<100
replace commune_s="00"+commune_s if xa>=100 & xa<1000
replace commune_s="0"+commune_s if xa>=1000 & xa<10000
*/`'

//urban/rural -identification form
*gen urban = .
gen urban = 0
replace urban =1 if village_type==1

gen rur_road = 0
replace rur_road = 1 if village_type==2
gen rur_woroad = 0
replace rur_woroad = 1 if village_type==3

//housing type
*gen separated_house = 0
*replace separated_house = 1 if c53a==2 //- Q53 (option 2)
*gen shared_house = c51==1 & c51~=. //- Q51
gen floor_area = q54_area_occupied //- Q54
replace floor_area = . if floor_area==999

gen nrooms = q55_rooms
replace nrooms = . if nrooms==999

//roof material (durable vs non durable material)- Q50
gen roof_mat1 = 0 
replace roof_mat1 = 1 if q50_roof==1 //Tile/sipax/concrete

gen roof_mat2 = 0 
replace roof_mat2 = 1 if q50_roof==2 //Zinc

gen roof_mat3 = 0 
replace roof_mat3 = 1 if q50_roof>=3 & q50_roof<=6 //Others (wood, bamboo, grass)

//wall material- Q51
gen wall_mat1 = 0 
replace wall_mat1 = 1 if q51_walls==1 //Brick/concrete

gen wall_mat2 = 0 
replace wall_mat2 = 1 if q51_walls==2 //Wood

gen wall_mat3 = 0 
replace wall_mat3 = 1 if q51_walls==3 //Bamboo

gen wall_mat4 = 0 
replace wall_mat4 = 1 if q51_walls==4 //Other

//floor material (durable vs non durable material)- Q52
gen floor_mat1 = 0 
replace floor_mat1= 1 if q52_floor==1 //Ceramic/tile

gen floor_mat2 = 0 
replace floor_mat2= 1 if q52_floor==2 //Concrete

gen floor_mat3 = 0 
replace floor_mat3= 1 if q52_floor==3 //Wood

gen floor_mat4 = 0 
replace floor_mat4= 1 if q52_floor==4|q52_floor==5 //Others/Bamboo

//own_house types Q49 option 1
gen own_house = 0 
replace own_house = 1 if q49_tenure_status==1

//rent from private individuals - Q49 opt 2
gen rent_house = 0
replace rent_house = 1 if q49_tenure_status==2

//electricity Q53 opt 1/2
gen grid_elec = 0
replace grid_elec = 1 if q53_electricity==1 | q53_electricity==2

//generator - Q53 opt 3
gen gen_elec = 0
replace gen_elec = 1 if q53_electricity== 3

//no electricity - Q53 opt 5
gen no_elec = 0
replace no_elec = 1 if q53_electricity== 4 | q53_electricity==5

//Energy for cooking
gen ene_elec = 0
replace ene_elec = 1 if q59_energy_cooking==1 //electricity 

gen ene_gas = 0
replace ene_gas = 1 if q59_energy_cooking==7 //gas

gen ene_wood = 0
replace ene_wood = 1 if q59_energy_cooking==3 //wood

gen ene_charcoal = 0
replace ene_charcoal = 1 if q59_energy_cooking==4|q59_energy_cooking==5 //Coal and Charcoal

//tap water (drinking and eating)
gen piped_water = 0 //Q56 - opt 1
replace piped_water = 1 if q56_water_source==1

gen well_water = 0 //Q56 - opt 2/3
replace well_water = 1 if q56_water_source==2|q56_water_source==3

//natural water: well, spring, rain q56  
gen nat_water = 0
replace nat_water = 1 if q56_water_source>=4 & q56_water_source<=6

//purchased water - Q56 
gen pur_water = 0
replace pur_water = 1 if q56_water_source==7

//toilet - tough one - why census has limited options
gen toilet_flush = 0 
replace toilet_flush = 1 if q58_type_toilet==1

gen toilet_pit = 0 
replace toilet_pit = 1 if q58_type_toilet>=2 & q58_type_toilet<=6

gen toilet_oth = 0
replace toilet_oth = 1 if q58_type_toilet==7
 
//HH assets - Q65 Yes = , No = 0

//1. Tractor																	
gen tractor = 0
replace tractor = 1 if q60_tractor==1
																	
//2. Car / Van																	
gen car = 0
replace car = 1 if q60_car_van==1

//3. Motor Bike																	
gen motorbike = 0
replace motorbike =1 if q60_motorbike==1

//4.  Bicycle																	
gen bicycle=0
replace bicycle=1 if q60_bicycle==1

//5. Boat																	
gen boat = 0
replace boat =1 if q60_boat==1

//6.  Radio																	
gen radio=0
replace radio=1 if q60_radio==1

//7. Television																	
gen tv = 0
replace tv = 1 if q60_television==1

//8. Telephone fixed																	
gen telephone = 0
replace telephone = 1 if q60_fixed_phone==1

//9. Cell phone																	
gen cellphone = 0
replace cellphone = 1 if q60_cell_phone==1

//10. Computer																	
gen computer = 0
replace computer = 1 if q60_computer==1

//11. Washing machine
gen washmach = 0
replace washmach=1 if q60_washing_machine==1

//12. Air-conditioner																	
gen ac = 0
replace ac = 1 if q60_air_conditioner==1
//13. Fan																	
gen fan = 0
replace fan = 1 if q60_fan==1

//14. Fridge/Freezer
gen fridge = 0
replace fridge=1 if q60_fridge_freezer==1

//15. Agricult- land																	
gen agri_land = 0
replace agri_land = 1 if q60_agriculture_land==1

*gen WEIGHT = hhsize

*tempfile census_hh
*save `census_hh', replace
save "$dataout\census_asset", replace

//merge all
use "$dataout\census_hh", clear
merge 1:1 province district village ea1 household using "$dataout\census_asset"
ta _merge
drop if _merge==2
drop _merge 

//hhsize dummy
gen loghhsize = log(hhsize)
gen hhsize_1 = hhsize==1
gen hhsize_2 = hhsize==2
gen hhsize_3 = hhsize==3
gen hhsize_4 = hhsize==4
gen hhsize_5 = hhsize==5
gen hhsize_6 = hhsize>=6 & hhsize~=.

gen child_1=(age1t14_sm==1) if age1t14_sm~=.
gen child_2=(age1t14_sm==2) if age1t14_sm~=.
gen child_3p=(age1t14_sm>2) if age1t14_sm~=.

gen ln_hdage=log(age_head)
gen urb_loghhsize=urban*loghhsize

//make sure there is no missing for all variables

//interaction
/* Later
ds depratio lsecedu_share usecedu_share evereduc_share majority tap_water nat_water pur_water no_toilet grid_elec gen_elec gasker_elec
local intlist `r(varlist)'
forv i=1(1)8 {
	foreach var of varlist `intlist' {
		gen int_`var'_`i' = region`i'*`var'
	}
}
*/

//CHECK this part carefully
//location ID (important to match with the census first)
* tinh  huyen xa     diaban 
* XX    YYY   ZZZZZ  WWW

gen lid2b = "1" + province_s + district_s
destring lid2b, replace
format %10.0g lid2b

*   province  district
* 1 XX       YY
//For lid2b: aggids(0 2 4)
//aggids(4) national
//aggids(2) get province
//aggids(0) get district

sort province district village ea1 household
ren hhid hhid_old
gen hhid = _n 

//adjust some variables  floor_area reg6 reg8
replace ln_hdage = 0 if ln_hdage==. //3obs

//drop old variable
*drop bookserial form_number continues_page exportfile q36_death_12_month- home_sheet

//regions

sort hhid

//save data for est
compress
saveold "$dataout/census2015_household_povmap.dta", replace

//----------------------------------------------------------
//get the mean at the province, district from the IND level data
use "$dataout\census_ind", clear

*local var urban hhsize male female /*pri_com_sum lsec_com_sum usec_com_sum unihi_com_sum employed_sum*/ /*employee_sum employer_sum selfemployed_sum */ priedu_share lsecedu_share usecedu_share literacy_share *_elec *_water no_toilet roof_mat wall_mat

local var hhsize male female work_agri_share work_ind_share work_ser_share work_other_share lsecedu_share usecedu_share  literacy_share employed_share selfemployed_share employee_share employer_share evereduc_share linschool_share  ethnicity1 ethnicity2 ethnicity3 ethnicity4 ethnicity_rest buddhist noreligion  married seperated widowed single dis_seeing dis_hearing dis_walking dis_remember dis_selfcare dis_comm literacy

local collvl province_s district_s  
foreach lvl of local collvl { 
	use "$dataout/census_ind.dta", clear
	ds `var'
	local var1 `r(varlist)'
	collapse (mean) `var1' [aw=WEIGHT], by(`lvl')	
	ren * *_m_`lvl'
	ren `lvl'_m_`lvl' `lvl'
	foreach vr of local var1 {
		la var `vr'_m_`lvl' "`lvl' mean of `vr'"
	}
	compress
	saveold "$dataout/listing_`lvl'.dta", replace
}

//----------------------------------------------------------
//get the count and share at the province district with age conditions from IND level data
use "$dataout\census_ind", clear
*local var pri_com lsec_com usec_com unihi_com employed /*employee employer selfemployed*/ dis_seeing dis_hearing  dis_walking dis_remember dis_selfcare dis_comm adult1564

local var pri_com lsec_com usec_com unihi_com vocedu employed employee employer  selfemployed work_agri work_ind work_ser work_other

local collvl province_s district_s 
foreach lvl of local collvl { 
	use "$dataout/census_ind.dta", clear
	ds `var'
	local var1 `r(varlist)'
	collapse (sum) `var1' adult1564 if age>=15 & age<=64, by(`lvl')	
	ren * *_c_`lvl'
	ren `lvl'_c_`lvl' `lvl'
	foreach vr of local var1 {
	    gen double `vr'_share_`lvl' = `vr'_c_`lvl'/adult1564_c_`lvl'
		la var `vr'_share_`lvl' "`lvl' share of `vr' ages 15-64"
		drop `vr'_c_`lvl'
	}
	compress
	saveold "$dataout/listing2_`lvl'.dta", replace
}

//----------------------------------------------------------
//get the mean at the tinh huyen xa from the HH level data
use "$dataout\census_asset", clear

local var urban rur_road rur_woroad floor_area nrooms roof_mat1 roof_mat2 roof_mat3 wall_mat1 wall_mat2 wall_mat3 wall_mat4 floor_mat1 floor_mat2 floor_mat3 floor_mat4 own_house rent_house grid_elec gen_elec no_elec ene_elec ene_gas ene_wood ene_charcoal piped_water well_water nat_water pur_water toilet_flush toilet_pit toilet_oth tractor car motorbike bicycle boat radio tv telephone cellphone computer washmach ac fan fridge agri_land

local collvl province_s district_s 
foreach lvl of local collvl { 
	use "$dataout\census_asset", clear
	ds `var'
	local var1 `r(varlist)'
	collapse (mean) `var1' [aw=WEIGHT], by(`lvl')	
	ren * *_m_`lvl'
	ren `lvl'_m_`lvl' `lvl'
	foreach vr of local var1 {
		la var `vr'_m_`lvl' "`lvl' mean of `vr'"
	}
	
	compress
	saveold "$dataout/listing_asset_`lvl'.dta", replace
}

local collvl village_s 
foreach lvl of local collvl { 
	use "$dataout\census_asset", clear
	
	local var1 floor_area nrooms
	collapse (median) `var1' [aw=WEIGHT], by(`lvl')	
	ren * *_median_`lvl'
	ren `lvl'_median_`lvl' `lvl'
	foreach vr of local var1 {
		la var `vr'_median_`lvl' "`lvl' median of `vr'"
	}
	
	compress
	saveold "$dataout/median_asset_`lvl'.dta", replace
}

* once we have census mean, we can merge it back to the census data
use "$dataout/census2015_household_povmap.dta", clear
local collvl province_s district_s 
foreach lvl of local collvl {
	merge m:1 `lvl' using "$dataout/listing_`lvl'.dta"
	ta _m
	drop _m
}

foreach lvl of local collvl {
	merge m:1 `lvl' using "$dataout/listing2_`lvl'.dta"
	ta _m
	drop _m
}

foreach lvl of local collvl {
	merge m:1 `lvl' using "$dataout/listing_asset_`lvl'.dta"
	ta _m
	drop _m
}

local collvl village_s 
foreach lvl of local collvl {
	merge m:1 `lvl' using "$dataout/median_asset_`lvl'.dta"
	ta _m
	drop _m
}

replace floor_area = floor_area_median_village_s if floor_area==.
replace nrooms = nrooms_median_village_s if nrooms==.
drop adult1564_c_district_s  adult1564_c_province_s
*gen double wgt_final = wt9*sokhau

ren *_province_s *_p_s
ren *_district_s *_d_s

ren selfemployed_share_*  selfemp_share_*
ren *_share_p_s *_sh_p_s
ren *_share_d_s *_sh_d_s
ren *_share_m_d_s *_sh_m_d_s
ren *_share_m_p_s *_sh_m_p_s
ren *_house_* *_hs_*

compress
sort lid2b hhid
saveold "$dataout/census2015_household_povmap.dta", replace

log close
