// LAP povmap data prep - survey 2018/9
clear all
/*
global datain  "C:\Users\wb495589\OneDrive - WBG\Lao PDR\Poverty assessment\1. Data\LECS6\1. Clean data"
global datain2 "C:\Users\wb495589\OneDrive - WBG\Lao PDR\Poverty map\Working folder\LECS 6\EAP Harmonized data LAO_2018_LECS"
global dataout "C:\Users\wb495589\OneDrive - WBG\Lao PDR\Poverty map\Tanida Working folder"
*/

global datain  c:\Users\wb327173\OneDrive - WBG\Downloads\EAP\LAO\FY22\Data\Survey\LAO_2018_LECS6\LAO_2018_LECS6_v01_M\Data\Stata\

global datain2 c:\Users\WB327173\OneDrive - WBG\Downloads\EAP\LAO\FY22\Data\Survey\LAO_2018_LECS6\LAO_2018_LECS6_v01_M_v02_A_EAPPOV\Data\Harmonized

global dataout c:\Users\wb327173\OneDrive - WBG\Downloads\EAP\LAO\FY22\Sae\Datafile\

cap log close
set more off
log using "$dataout\survey2018_prep.txt", text replace


/*Demographic Variables*/
use "$datain\F4-C-S1-S2.dta", clear
merge 1:1 hhid pid using "$datain\F4-S3.dta"
ta _m
drop _m

//HH level
merge m:1 hhid using "$datain\hhinfo.dta"
keep if _m==3
drop _merge

//merge with village data to get district
ren village village_id
merge m:1 village_id using "$datain\F2.dta", keepus(village_admin_id)
drop _merge //match 100%
gen district_s = substr(village_admin_id,3,2)
ren village_id village

//drop if members are other, not in HH.
*drop if m1ac3==7 | m1ac3==9

//Major ethnicity: Lao	01; Khmou	09; Hmong 41; 
gen ethnicity1 = 0
replace ethnicity1 = inrange(p01q08, 1,8)
gen ethnicity2 = 0
replace ethnicity2 = inrange(p01q08, 9,40)
gen ethnicity3 = 0
replace ethnicity3 = inrange(p01q08, 41,42)
gen ethnicity4 = 0
replace ethnicity4 = inrange(p01q08, 43,49)
gen ethnicity_rest = 0
replace ethnicity_rest = inrange(p01q08, 50,51)

//religion (census has yes/no only), then name of regilion

//urban/rural
cap drop urban
gen urban = 0
replace urban =1 if village_type==1

gen rur_road = 0
replace rur_road = 1 if village_type==2

gen rur_woroad = 0
replace rur_woroad = 1 if village_type==3

//needs to check if we have the popsize classification

//gender
gen male = p01q04==1
gen female = p01q04==2

//age
gen age = p01q06
**fix ages which are not consistent with edlevel & year of birth
replace age=14 if hhid==12280003 & pid==3 & age==4
replace age=52 if hhid==15810064 & pid==1 & age==0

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

//household head
gen head = 0
replace head = 1 if p01q03==1
tab head

*check to see if each HH has one head.
bys hhid: egen x = sum(head)
ta x
drop x

//Dependency Ratio
gen ch14 = age<=14
gen ad14 = age>14 & age~=.
gen eld = age>=65 & age~=.
gen adult1564 = age>=15 & age<=64
egen depmem = rowtotal(ch14 eld),m
bys hhid (pid): egen adult1564s = sum(adult1564)
bys hhid (pid): egen depmems = sum(depmem)
gen depratio = depmems/adult1564s
la var depratio "Dependency ratio"
replace depratio = 0 if depratio==.

//married 
gen married = 0
replace married = 1 if p01q07==2
gen seperated = 0
replace seperated = 1 if p01q07==4|p01q07==3
gen widowed = 0
replace widowed = 1 if p01q07==5
gen single = 0
replace single = 1 if p01q07==1

/*Check the consistency of age and marital status*/
*sum age if marstat>1&marstat!=. 
/*Youngest==13*/

//attending school
gen school = 0
replace school = 1 if p031q08==1|p031q08==2

//Share of kids in school in the HH, ages between 6 and 18
gen t1 = 0
replace t1 = 1 if (school == 1) & age>=6 & age<=18
gen child6_18 = age>=6 & age<=18
bys hhid (pid): egen n_inschool = sum(t1)
bys hhid (pid): egen n_child6_18 = sum(child6_18)
gen linschool_share = n_inschool/n_child6_18
replace linschool_share = 0 if linschool_share==.
la var linschool_share "Children in school share ages 6-18 in HH"
drop t1

//current level of attending


//completed level of education - Q16
gen pri_com = 0 //primary
replace pri_com = 1 if (p031q09a==2 & inrange(p031q09b,1,4)) |(p031q12a==2 & inrange(p031q12b,1,3)) |(p031q12a==1 & inrange(p031q12b,5,6))

gen lsec_com = 0 //lower secondary 
replace lsec_com = 1 if (p031q09a==3 & inrange(p031q09b,5,7)) |(p031q12a==2 & inlist(p031q12b,4)) |(p031q12a==3 & inrange(p031q12b,5,6))

gen usec_com = 0 //upper secondary & vocational 
replace usec_com = 1 if (p031q09a==4 & inrange(p031q09b,1,5)) | (p031q09a==5 & inrange(p031q09b,1,4)) |(p031q12a==3 & inlist(p031q12b,7)) |(p031q12a==4 & inrange(p031q12b,1,5))  |(p031q12a==5 & inrange(p031q12b,1,3))

gen unihi_com = 0 //college and uni and above
*replace unihi_com = 1 if c16>=7 & c16<=10
* move college to the vocational categories
replace unihi_com = 1 if (p031q09a==5 & inrange(p031q09b,5,9)) | (p031q09a==6) |(p031q12a==5 & inrange(p031q12b,4,9))|(p031q12a==6) 

gen vocedu = . //vocational edu /college
//replace vocedu = 1 if q20_highest_education>=41 & q20_highest_education<=43

gen lsec_abv = 0 //lower secondary or THCS and above
replace lsec_abv = 1 if lsec_com == 1| usec_com == 1 | unihi_com == 1

gen usec_abv = 0 //upper secondary or THPT and above
replace usec_abv = 1 if usec_com == 1 | unihi_com == 1

la var pri_com "Primary completion"
la var lsec_com "lower secondary completion"
la var usec_com "upper secondary completion"
la var lsec_abv "lower secondary and above completion"
la var usec_abv "upper secondary and above completion"
la var unihi_com "University and higher completion"
la var vocedu "Vocational education/college"

//Count number of member with such education level - lsec_abv
gen t1 = 0
replace t1 = 1 if (lsec_abv == 1) & age>=15 & age<=64
bys hhid (pid): egen n_lsec_abv = sum(t1)
gen lsecedu_share = n_lsec_abv/adult1564s
replace lsecedu_share = 0 if lsecedu_share==.
la var lsecedu_share "Education share - lower secondary and above - 15-64"
drop t1

//Count number of member with such education level - usec_abv
gen t1 = .
replace t1 = 1 if (usec_abv== 1) & age>=15 & age<=64
bys hhid (pid): egen n_usec_above = sum(t1)
gen usecedu_share = n_usec_above/adult1564s
replace usecedu_share = 0 if usecedu_share==.
la var usecedu_share "Education share - upper sec and above - 15-64"
drop t1	

//read and write
gen literacy = 0
replace literacy = 1 if (p031q02==1 | p031q02==2) & (p031q03==1| p031q03==2) 

gen t1 = .
replace t1 = 1 if (literacy== 1) & age>=15 & age<=64
bys hhid (pid): egen t2 = sum(t1)
gen literacy_share = t2/adult1564s
replace literacy_share = 0 if literacy_share==.
drop t1	t2
la var literacy_share "Read and write share among adults 15-64"

//everattd - ever attended school
gen everattd=0
replace everattd=1 if p031q04==1

gen t1 = .
replace t1 = 1 if (everattd== 1) & age>=15 & age<=64
bys hhid (pid): egen t2 = sum(t1)
gen evereduc_share = t2/adult1564s
replace evereduc_share = 0 if evereduc_share==.
la var evereduc_share "Ever educated among adults 15-64"
drop t1	t2

//disability
//Census disability might be useful at the aggregated level.

//employment: survey last 12 months, census last 7 days - will not be comparable for this. 
//However, census employment info can be used to indicate labor/job market in the area.

//hhsize
bys hhid: gen hhsize = _N

tempfile data1
save `data1', replace

//HEAD information
use `data1', clear
keep if head==1
local vhead age male female ethnicity1 ethnicity2 ethnicity3 ethnicity4 ethnicity_rest age1t14 age15t24 age25t64 age65pl married widowed seperated single literacy everattd pri_com lsec_com usec_com unihi_com vocedu lsec_abv usec_abv  
keep hhid `vhead'
isid hhid
//drop 1 hh
*duplicates drop hid, force
rename * *_head

ren hhid_head hhid 

foreach var of varlist *_head {
	la var `var' "`=substr("`var'",1,`=length("`var'")-5')' of HH head" 
}
tempfile headdata
save `headdata', replace

//HH level count/sum mean max
use `data1', clear
local vhhlevel  male female ethnicity1 ethnicity2 ethnicity3 ethnicity4 ethnicity_rest  age1t14 age15t24 age25t64 age65pl married widowed seperated single literacy pri_com lsec_com usec_com unihi_com vocedu lsec_abv usec_abv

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

collapse (sum) `sumvars' (max) `maxvars' , by(hhid)
foreach var of varlist *_sm {
	la var `var' "Sum of `=substr("`var'",1,`=length("`var'")-4')' at HH level"	
}

foreach var of varlist *_mx {
	la var `var' "At least 1 of `=substr("`var'",1,`=length("`var'")-4')' at HH level"		
}
ren *_mx *_yn
save `mixeddata', replace

use `datacol', clear
collapse (mean) `meanvars', by(hhid)
foreach var of varlist *_mn {	
	la var `var' "Mean of `=substr("`var'",1,`=length("`var'")-5')' at HH level"	
}
merge 1:1 hhid using `mixeddata'
ta _merge
drop _merge
save `mixeddata', replace

//Combine data
use `data1', clear
bys hhid (pid): gen keep = _n==1
keep if keep==1
drop keep


//already HH level
keep hhid district_s hhsize hhweight personweight urban rur_road rur_woroad depratio linschool_share lsecedu_share usecedu_share evereduc_share literacy_share

merge 1:1 hhid using `headdata'
ta _merge
keep if _merge==3
drop _merge

merge 1:1 hhid using `mixeddata'
ta _merge
keep if _merge==3
drop _merge

tempfile dataall
save `dataall', replace

//HH level data
use "$datain\F4-S8.dta", clear

//housing type
*gen separated_house = m7c3==2
*gen shared_house = m7c1>1 & m7c1~=.
gen floor_area = p081q10 

gen nrooms = p081q09 //might not be comparable
replace nrooms = 12 if nrooms>=12

//roof material (durable vs non durable material)- Q50
gen roof_mat1 = 0 
replace roof_mat1 = 1 if p081q06==1 | p081q06==4 //Tile/sipax/concrete

gen roof_mat2 = 0 
replace roof_mat2 = 1 if p081q06==3 //Zinc

gen roof_mat3 = 0 
replace roof_mat3 = 1 if p081q06>=5 & p081q06<=6 //Others (wood, bamboo, grass)
replace roof_mat3 = 1 if p081q06==2 

//wall material, first
gen wall_mat1 = 0 
replace wall_mat1 = 1 if p081q05a>=1 & p081q05a<=3 //Brick/concrete

gen wall_mat2 = 0 
replace wall_mat2 = 1 if p081q05a==4 //Wood

gen wall_mat3 = 0 
replace wall_mat3 = 1 if p081q05a==5 //Bamboo

gen wall_mat4 = 0 
replace wall_mat4 = 1 if p081q05a>=6 & p081q05a<=8 //Other

//floor material (durable vs non durable material)- Q52
gen floor_mat1 = 0 
replace floor_mat1= 1 if p081q07==1 | p081q07==2 //Ceramic/tile

gen floor_mat2 = 0 
replace floor_mat2= 1 if p081q07==3 //Concrete

gen floor_mat3 = 0 
replace floor_mat3= 1 if p081q07==4 //Wood

gen floor_mat4 = 0 
replace floor_mat4= 1 if p081q07>=5 & p081q07<=7 //Others/Bamboo

//own_house types
gen own_house = 0
replace own_house = 1 if p081q01==1

//rent from private individuals - Q49 opt 2
gen rent_house = 0
replace rent_house = 1 if p081q01==2

//electricity Q53 opt 1/2
gen grid_elec = 0
replace grid_elec = 1 if p081q19==1

//generator - Q53 opt 3
gen gen_elec = 0
replace gen_elec = 1 if p081q19==2

//no electricity - Q53 opt 5
gen no_elec = inlist(p081q19,3,7)
*replace no_elec = 1 if q53_electricity==5

//Energy for cooking
gen ene_elec = 0
replace ene_elec = 1 if p081q18==1 //electricity 

gen ene_gas = 0
replace ene_gas = 1 if p081q18==7 //gas

gen ene_wood = 0
replace ene_wood = 1 if p081q18==3 //wood

gen ene_charcoal = 0
replace ene_charcoal = 1 if p081q18==4|p081q18==5 //Coal and Charcoal

//tap water (drinking and eating)
gen piped_water = 0 //Q56 - opt 1
replace piped_water = 1 if p081q11==1 | p081q11==2

gen well_water = 0 //Q56 - opt 2/3
replace well_water = 1 if p081q11==3|p081q11==4

//natural water: well, spring, rain q56  
gen nat_water = 0
replace nat_water = 1 if p081q11>=5 & p081q11<=6

//purchased water - Q56 
gen pur_water = 0
replace pur_water = 1 if p081q11==7

//toilet - tough one - why census has limited options
gen toilet_flush = 0 
replace toilet_flush = 1 if p081q15>=1 & p081q15<=4

gen toilet_pit = 0 
replace toilet_pit = 1 if p081q15>=5 & p081q15<=10  // redefine to match census 

gen toilet_oth = 0
replace toilet_oth = 1 if p081q15==11 | p081q15==12

drop p08*
tempfile housing
save `housing', replace

//HH assets
use "$datain\F4-S7.dta", clear

//1. Tractor	15/16																
gen tractor = 0
replace tractor = 1 if p071q01a_item==15 & p071q01c>0 & p071q01c~=.
replace tractor = 1 if p071q01a_item==16 & p071q01c>0 & p071q01c~=.

//2. Car / Van	4																
gen car = 0
replace car = 1 if p071q01a_item==4 & p071q01c>0 & p071q01c~=.

//3. Motor Bike		5															
gen motorbike = 0
replace motorbike = 1 if p071q01a_item==5 & p071q01c>0 & p071q01c~=.

//4.  Bicycle	6																
gen bicycle=0
replace bicycle = 1 if p071q01a_item==6 & p071q01c>0 & p071q01c~=.

//5. Boat	19																
gen boat = 0
replace boat = 1 if p071q01a_item==19 & p071q01c>0 & p071q01c~=.

//6.  Radio		23															
gen radio=0
replace radio = 1 if p071q01a_item==23 & p071q01c>0 & p071q01c~=.

//7. Television		22															
gen tv = 0
replace tv = 1 if p071q01a_item==22 & p071q01c>0 & p071q01c~=.

//8. Telephone fixed 24
gen telephone = 0
replace telephone = 1 if p071q01a_item==24 & p071q01c>0 & p071q01c~=.

//9. Cell phone		25															
gen cellphone = 0
replace cellphone = 1 if p071q01a_item==25 & p071q01c>0 & p071q01c~=.

//10. Computer		28															
gen computer = 0
replace computer = 1 if p071q01a_item==28 & p071q01c>0 & p071q01c~=.

//11. Washing machine 10
gen washmach = 0
replace washmach = 1 if p071q01a_item==10 & p071q01c>0 & p071q01c~=.

//12. Air-conditioner																	
gen ac = 0
replace ac = 1 if p071q01a_item==29 & p071q01c>0 & p071q01c~=.

//13. Fan																	
*gen fan = 0
*replace fan = 1 if q60_fan==1

//14. Fridge/Freezer
gen fridge = 0
replace fridge = 1 if p071q01a_item==8 & p071q01c>0 & p071q01c~=.

//15. Agricult- land
/*																	
gen agri_land = 0
replace agri_land = 1 if p071q01a_item==1 & p071q01c>0 & p071q01c~=.  // this is just a plot of land 
*/
preserve 
use "$datain\F4-S11-013.dta", clear 
gen agri_land = 0
replace agri_land = 1 if p11s1q01 == 1
keep hhid agri_land
collapse (max) agri_land, by(hhid)
tempfile ag_land
save `ag_land', replace
restore 
merge m:1 hhid using `ag_land', keep(match) nogen 


collapse (sum) tractor - agri_land, by(hhid)
foreach var of varlist tractor - agri_land {
    replace `var' = 1 if `var'>1 & `var'~=.
}

su tractor - agri_land
tempfile assets
save `assets', replace

//welfare data

use "$datain2\LAO_2018_LECS_v01_M_v02_A_EAPPOV_POV.dta" , clear
destring hid, replace
ren hid hhid

/*
apoverty welf_nat [aw= wta_pov], line(3370916)

 The poverty line is set at 3370916 units
----------------------------------------------
     Poverty measures of welf_nat |   welf_nat
----------------------------------+-----------
                Headcount ratio % |     18.326
Extreme Poverty Headcount ratio % |      0.869
----------------------------------------------
*/

keep hhid  hhsize welf_nat povline wta_pov
ren hhsize hhsize_n

tempfile welfare
save `welfare', replace

//merge all
use `dataall', replace
merge 1:1 hhid using `assets'
ta _merge
drop _merge 

merge 1:1 hhid using `housing'
ta _merge
drop _merge 

merge 1:1 hhid using `welfare'
ta _merge
/*
. ta _merge

                 _merge |      Freq.     Percent        Cum.
------------------------+-----------------------------------
        master only (1) |      1,571       15.67       15.67
            matched (3) |      8,457       84.33      100.00
------------------------+-----------------------------------
                  Total |     10,028      100.00

*/
keep if _m==3
drop _merge 

//hhsize dummy
gen loghhsize = log(hhsize)
gen hhsize_1 = hhsize==1
gen hhsize_2 = hhsize==2
gen hhsize_3 = hhsize==3
gen hhsize_4 = hhsize==4
gen hhsize_5 = hhsize==5
gen hhsize_6 = hhsize>=6 & hhsize~=.

la var loghhsize "log of hhsize"
la var hhsize_1 "Household with 1 member"
la var hhsize_2 "Household with 2 members"
la var hhsize_3 "Household with 3 members"
la var hhsize_4 "Household with 4 members"
la var hhsize_5 "Household with 5 members"
la var hhsize_6 "Household with 6+ members"

gen child_1=(age1t14_sm==1) if age1t14_sm~=.
gen child_2=(age1t14_sm==2) if age1t14_sm~=.
gen child_3p=(age1t14_sm>2) if age1t14_sm~=.
la var child_1 "Have 1 member age 1 to 14"
la var child_2 "Have 2 members age 1 to 14"
la var child_3p "Have 3+ members age 1 to 14"

gen ln_hdage=log(age_head)
gen urb_loghhsize=urban*loghhsize
la var ln_hdage "log of household head age"
la var urb_loghhsize "interaction of urban and loghhsize"

*replace floor_area = 73 if floor_area==. //median [can update once we know from census]

//region dummies
ta region, gen(region)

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

//String IDs
tostring prov, gen(province_s)
*tostring district, gen(district_s)
tostring village, gen(village_s)

replace province_s="0"+province_s if prov<=9

*replace district_s="0"+district_s if district<=9

replace village_s="00"+village_s if village<=9
replace village_s="0"+village_s if village>=10 & village<=99 
drop if prov==.
gen lid2b = "1" + province_s + district_s
destring lid2b, replace
format %10.0g lid2b

*   province  district
* 1 XX       YY
//For lid2b: aggids(0 2 4)
//aggids(4) national
//aggids(2) get province
//aggids(0) get district

sort hhid
*gen hhid = _n 

*gen double lnpcexp = ln(p_rl1tot1_exp) //2018
gen double lnpcexp = ln(welf_nat) //2020
//povline

//save data for est
compress
saveold "$dataout/survey2018_household_povmap.dta", replace

// once we have census mean, we can merge it back to the survey data
use "$dataout/survey2018_household_povmap.dta", clear
local collvl province_s district_s
foreach lvl of local collvl {
	merge m:1 `lvl' using "$dataout/listing_`lvl'.dta"
	ta _m
	drop if _m==2
	drop _m
}

foreach lvl of local collvl {
	merge m:1 `lvl' using "$dataout/listing2_`lvl'.dta"
	ta _m
	drop if _m==2
	drop _m
}

foreach lvl of local collvl {
	merge m:1 `lvl' using "$dataout/listing_asset_`lvl'.dta"
	ta _m
	drop if _m==2
	drop _m
}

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
saveold "$dataout/survey2018_household_povmap.dta", replace

log close