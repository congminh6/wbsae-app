clear all
set more off
global path \\wbgfscifs01\GPWG-GMD\Datalib\Minh\lao\
global input $path
global results $path\\results
global do $path

cap log close
set matsize 11000

local seed 23424
local addlist no bcox lnskew

global lhs lnpcexp
//For provinces 3 5 7 - regional model and simulation
foreach i of numlist 1 2 4 6 8(1)18 {
*forv i=2 4 6 8(1)18 { //change it here if we want to run one region at a time
    foreach add of local addlist {
		if "`add'"=="no" local add 
		noi dis "Begin - province `i' - `mod' - `add'"

		global selected
		global zvar
		global yhat
		global yhat2
			
		cap log close
		log using "$results\\finalmodel_all\\prov_sim_`i'_`add'_final.txt", text replace
		
		if `i'==1 { //prov1/reg1
			global selected age15t24_sm age15t24_yn age1t14_sm age25t64_head nrooms depratio ene_charcoal male_mn single_yn village_type female_yn usecedu_share tv literacy_mn roof_mat2
		
			global zvar village_type age1t14_sm usecedu_share

			global yhat usecedu_share village_type age25t64_head

			global yhat2
						
			*local add bcox
		}
		
		if `i'==2 { //prov2	 [7.8] lnskew
			global selected usecedu_share literacy_mn widowed_head single_mn cellphone ene_wood ethnicity4_head pri_com_mn fan_m_d_s nrooms married_yn hhsize_4
			global zvar literacy_mn hhsize_4
			global yhat literacy_mn hhsize_4 married_yn
			global yhat2 married_yn hhsize_4
			
			*local add lnskew
		}
		
		if `i'==3 { //prov3
			//extract from reg2 model
		}
		
		if `i'==4 { //prov4	 lnskew [28.59%]	
			global selected floor_mat4 floor_mat3 age1t14_yn single_mn nrooms ln_hdage usec_abv_head widowed_sm ene_wood village_type ethnicity2_mn
			global zvar ene_wood
			global yhat ene_wood
			global yhat2 ene_wood
			
			*local add lnskew	
		}
			
		if `i'==5 { //prov5
			//extract reg2
		}
		
		if `i'==6 { //prov6 no [20.54]
			//region 6 - pct 5 -sw
			global selected age15t24_mn widowed_mn age25t64_sm nrooms age65pl_sm cellphone pri_com_sm toilet_oth_m_d_s computer depratio ene_wood ethnicity1_yn urb_loghhsize literacy_mn single_yn village_type
			global zvar urb_loghhsize ene_wood computer depratio
			global yhat depratio computer urb_loghhsize cellphone
			global yhat2 computer urb_loghhsize

			*local add 
		}
		
		if `i'==7 { //prov7
			//extract reg2
		}
		
		if `i'==8 { //prov8 bcox [21.20]
			global selected village_type age25t64_mn nrooms ethnicity4_m_p_s literacy_mn nrooms_m_p_s  single_mn married_yn tv age_head  ethnicity2_yn tractor_m_d_s hhsize_4 hhsize_m_d_s age25t64_yn pri_com_mn child_1 urb_loghhsize evereduc_share widowed_mn male_yn   female_yn
			
			global zvar ene_wood hhsize_4 literacy_yn hhsize_m_d_s age1t14_mn tv tractor_m_d_s pri_com_mn
			
			global yhat ene_wood
			
			global yhat2 nrooms_m_p_s tractor_m_d_s nrooms	
			*local add bcox
		}	
			
		if `i'==9 { //prov9 bcox [25.73]
			global selected age25t64_mn agri_land married_head cellphone child_1 child_2 child_3p  motorbike tv everattd_head floor_area floor_area_m_p_s   toilet_flush hhsize_6  linschool_share lsec_abv_head lsec_com_head single_yn wall_mat2_m_p_s
			
			global zvar married_head tv floor_area hhsize_3 nrooms
			
			global yhat linschool_share hhsize_6 tv wall_mat2_m_p_s hhsize_3 married_head nrooms floor_area floor_mat4
			
			global yhat2 tv floor_mat4 married_head floor_area
			*local add bcox
		}
		
		if `i'==10 { //prov10 pov [8.15]
			global selected hhsize_6 age1t14_yn single_yn motorbike radio male_yn ethnicity3_head lsec_abv_head evereduc_share female_yn nrooms tv hhsize_3
			global zvar hhsize_6 evereduc_share ethnicity3_head
			global yhat ethnicity3_head evereduc_share hhsize_6
			global yhat2 hhsize_6 hhsize_3
			*local add 
		}
		
		if `i'==11 { //prov11 pov no [23.76]
			/*
			global selected married_yn literacy_mn age25t64_head nrooms rur_road_m_d_s single_mn ene_wood male_yn ethnicity2_m_d_s male_head roof_mat1_m_d_s rur_road hhsize_6
			global zvar rur_road single_mn male_yn
			global yhat rur_road_m_d_s rur_road male_yn
			global yhat2 rur_road rur_road_m_d_s male_yn
			local add 
			*/
			/*
			*5%	
			global selected rur_road_m_d_s male_head rur_road age25t64_head male_yn married_yn single_mn ene_wood hhsize_6 ethnicity1_m_d_s literacy_mn nrooms
			global zvar rur_road_m_d_s ethnicity1_m_d_s male_yn single_mn
			global yhat male_yn ethnicity1_m_d_s rur_road_m_d_s
			global yhat2 ethnicity1_m_d_s male_yn
			local add
			*/
			
			*10% - best 
			global selected widowed_mn age15t24_yn married_head nrooms age25t64_sm male_yn cellphone single_mn depratio floor_area usec_com_mn ethnicity1_m_d_s floor_area_m_d_s
			global zvar married_head age25t64_sm
			global yhat married_head age25t64_sm
			global yhat2 age25t64_sm married_head
			*local add 
			
			/*
			*15%
			global selected age15t24_yn usec_com_mn pri_com_head age25t64_head age25t64_sm nrooms boat pri_com_sm depratio floor_area male_yn rur_road
			global zvar depratio age25t64_head
			global yhat depratio
			global yhat2 depratio
			local add  
			*/
		}
		
		if `i'==12 { //prov12  pov no [24.04]
			global selected age25t64_mn agri_land married_head cellphone  child_2 child_3p ene_gas   everattd_head floor_area floor_area_m_p_s floor_mat4 hhsize_3 toilet_flush hhsize_6 nrooms linschool_share lsec_abv_head lsec_com_head single_yn wall_mat2_m_p_s
			
			global zvar married_head tv floor_area hhsize_3 nrooms
			
			global yhat linschool_share hhsize_6 tv wall_mat2_m_p_s hhsize_3 married_head nrooms floor_area floor_mat4
			
			global yhat2 tv floor_mat4 married_head floor_area
			*local add 
		}
		
		if `i'==13 { //prov13 no [28.44]
			global selected  agri_land  child_2 child_3p ene_gas motorbike tv everattd_head floor_area floor_area_m_p_s floor_mat4 hhsize_3 toilet_flush hhsize_6 nrooms linschool_share lsec_abv_head lsec_com_head single_yn wall_mat2_m_p_s
			
			global zvar married_head tv floor_area hhsize_3 nrooms
			
			global yhat linschool_share hhsize_6 tv wall_mat2_m_p_s hhsize_3 married_head nrooms floor_area floor_mat4
			
			global yhat2 tv floor_mat4 married_head floor_area
			*local add 
		}
		
		if `i'==14 { //prov14 no [30.47]
			global selected age15t24_yn   cellphone  toilet_oth_m_p_s  depratio ethnicity1_yn  lsec_abv_head  hhsize_6  literacy_share male_yn single_yn

			global zvar literacy_share
			global yhat urban cellphone literacy_share
			global yhat2 cellphone single_yn male_yn
			*local add 
		}
		
		if `i'==15 { //prov15 lnskew [29.8]
			global selected ene_wood depratio ac married_sm age15t24_yn roof_mat2 age25t64_sm wall_mat3 car rur_road evereduc_share grid_elec toilet_flush nrooms ln_hdage literacy_share gen_elec nat_water bicycle hhsize_2 linschool_share child_1 hhsize_1 pri_com_head widowed_sm hhsize_5 hhsize_4 tractor washmach hhsize_3 pri_com_yn
			global zvar bicycle hhsize_1 child_1 pri_com_yn
			global yhat car
			global yhat2 linschool_share child_1 ln_hdage hhsize_4 evereduc_share
			*local add lnskew
		}
		
		if `i'==16 { //prov16 bcox [12.33]
			global selected age15t24_yn   cellphone  toilet_oth_m_p_s computer depratio  roof_mat2 lsec_abv_head hhsize_3 hhsize_6 urban literacy_share  single_yn

			global zvar literacy_share
			global yhat urban cellphone literacy_share
			global yhat2 cellphone single_yn male_yn
			*local add bcox
		}
		
		if `i'==17 { //prov17 lnskew [26.75]
			global selected age15t24_yn widowed_yn age65pl_sm   toilet_oth_m_p_s  depratio  roof_mat2 lsec_abv_head hhsize_3 hhsize_6 urban literacy_share male_yn 

			global zvar literacy_share
			global yhat urban cellphone literacy_share
			global yhat2 cellphone single_yn male_yn
			*local add lnskew
		}
		
		if `i'==18 { //prov18 lnskew [9.96]
			global selected ene_wood single_yn hhsize_4 usec_com_mn age15t24_yn male_head cellphone married_yn age_head urb_loghhsize
			global zvar male_head urb_loghhsize hhsize_4
			global yhat 
			global yhat2 male_head hhsize_4 ene_wood
			*local add lnskew
		}
		
		*************************
		****** Simulation  ******
		*************************
		* Bring census data
		* Import census into mata file

		global census "$input/census2015_household_povmap_prov`i'.dta"
		global matadata "$input/Census_prov`i'.mata"
		sae data import, varlist($selected $zvar $yhat $yhat2 WEIGHT province_s district_s) area(lid2b) uniqid(hhid) datain("$census") dataout("$matadata")
		
		* Simulation
		use "$input/survey2018_household_povmap_prov`i'.dta", clear
		
		cap sae sim h3 $lhs $selected [aw=personweight],  area(lid2b) uniqid(hhid) lny `add' ///
			matin($matadata) zvar($zvar) yhat($yhat) yhat2($yhat2) ///
			mcrep(100) bsrep(200) pwcensus(WEIGHT) indicators(FGT0) pline(3370916) aggids(0 2 4) seed(`seed')
			
		if _rc==0 {
			li, sep(0)
			save "$results\\finalmodel_all\\result_prov_`i'_`add'_final", replace
			mat list r(coef)	
			xml_tab  bOLS bGLS,  save("c:\Temp\prov_`i'_`add'_final.xls") replace
		}	
		else {
			noi dis "'add' is NOT running"
		}
		cap log close
	} // addlist
}
