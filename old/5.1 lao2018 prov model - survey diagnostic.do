//province diagnostic - import the beta into survey across all percentiles (20) of the distrubution
clear all
set more off
global path \\wbgfscifs01\GPWG-GMD\Datalib\Minh\lao\
global input $path
global results $path\\results\\prov\\
global do $path

cap log close
set matsize 11000

local seed 648743

local modlist selected
local addlist no bcox lnskew

global lhs lnpcexp

forv i=1(1)18 { //change it here if we want to run one region at a time			
	noi dis "Begin - province `i'"
	global selected
	global zvar
	global yhat
	global yhat2
	local plines
	
	cap log close
	log using "$results\survey_prov_sim_`i'.txt", text replace
	//rescale plines by 1000000,  replace plines = plines/1000000
		
	if `i'==1 { //prov1/reg1
		local plines 2.5092615 3.6358702 4.5324825 5.352689 5.6671015 6.442202 7.0346775 7.593218 8.412964 9.110928 9.785218 10.635136 11.675457 12.693498 13.645164 15.150453 17.275164 20.884364 25.23542 31.512516 
		global selected age15t24_sm age15t24_yn age1t14_sm age25t64_head nrooms depratio ene_charcoal male_mn single_yn village_type female_yn usecedu_share tv literacy_mn roof_mat2
	
		global zvar village_type age1t14_sm usecedu_share

		global yhat usecedu_share village_type age25t64_head

		global yhat2
					
		local add bcox
	}
	
	if `i'==2 { //prov2	 [7.8] lnskew
		local plines 2.4719812 3.1417485 3.495277 3.959281 4.224453 4.5732935 4.923745 5.195075 5.439082 5.786989 6.125548 6.670471 7.351905 8.302021 8.90348 9.88463 10.913022 11.966176 14.338506 18.326958 
		global selected usecedu_share literacy_mn widowed_head single_mn cellphone ene_wood ethnicity4_head pri_com_mn fan_m_d_s nrooms married_yn hhsize_4
		global zvar literacy_mn hhsize_4
		global yhat literacy_mn hhsize_4 married_yn
		global yhat2 married_yn hhsize_4
		
		local add lnskew
	}
	
	if `i'==3 { //prov3
		//extract from reg2 model
		local plines 2.1780335 2.9742442 3.4394275 4.0070137 4.3108735 4.672355 5.1352325 5.6020715 6.126518 6.714701 7.328877 7.997312 8.538153 9.458348 10.433043 11.199944 13.099174 16.080186 21.130592 40.0125 
		global selected village_type age25t64_mn nrooms ethnicity4_m_p_s literacy_mn nrooms_m_p_s ene_wood single_mn married_yn tv age_head literacy_yn ethnicity2_yn tractor_m_d_s hhsize_4 hhsize_m_d_s age25t64_yn pri_com_mn child_1 urb_loghhsize evereduc_share widowed_mn male_yn age1t14_mn radio female_yn
		
		global zvar ene_wood hhsize_4 literacy_yn hhsize_m_d_s age1t14_mn tv tractor_m_d_s pri_com_mn

		global yhat ene_wood

		global yhat2 nrooms_m_p_s tractor_m_d_s nrooms	
									
		local add lnskew
	}
	
	if `i'==4 { //prov4	 lnskew [28.59%]	
		local plines 1.7910056 2.1663208 2.4820402 2.7931775 3.034616 3.2052127 3.5033993 3.873784 4.152516 4.572177 4.917539 5.28687 5.777064 6.2041555 6.972736 7.9762875 9.637234 11.861324 16.550592 27.021608 
		global selected floor_mat4 floor_mat3 age1t14_yn single_mn nrooms ln_hdage usec_abv_head widowed_sm ene_wood village_type ethnicity2_mn
		global zvar ene_wood
		global yhat ene_wood
		global yhat2 ene_wood
		
		local add lnskew	
	}
		
	if `i'==5 { //prov5
		//extract reg2
		local plines 1.5796693 2.5166978 2.839211 3.121878 3.4251848 3.6810145 3.8765585 4.175096 4.3744905 4.703281 5.0466675 5.439926 6.3233625 6.729719 7.3349385 8.104015 8.978944 10.006381 12.515115 18.585254 
		global selected village_type age25t64_mn nrooms ethnicity4_m_p_s literacy_mn nrooms_m_p_s ene_wood single_mn married_yn tv age_head literacy_yn ethnicity2_yn tractor_m_d_s hhsize_4 hhsize_m_d_s age25t64_yn pri_com_mn child_1 urb_loghhsize evereduc_share widowed_mn male_yn age1t14_mn radio female_yn
		
		global zvar ene_wood hhsize_4 literacy_yn hhsize_m_d_s age1t14_mn tv tractor_m_d_s pri_com_mn

		global yhat ene_wood

		global yhat2 nrooms_m_p_s tractor_m_d_s nrooms	
									
		local add lnskew
	}
	
	if `i'==6 { //prov6 no [20.54]
		//region 6 - pct 5 -sw
		local plines 2.3644497 2.5014682 3.0289535 3.208459 3.433273 3.6843337 3.9166703 4.1540393 4.3999075 4.671225 5.007586 5.398514 5.87045 6.312145 6.980227 7.6412925 8.530522 9.762209 11.814922 15.978278 
		global selected age15t24_mn widowed_mn age25t64_sm nrooms age65pl_sm cellphone pri_com_sm toilet_oth_m_d_s computer depratio ene_wood ethnicity1_yn urb_loghhsize literacy_mn single_yn village_type
		global zvar urb_loghhsize ene_wood computer depratio
		global yhat depratio computer urb_loghhsize cellphone
		global yhat2 computer urb_loghhsize

		local add 
	}
	
	if `i'==7 { //prov7
		//extract reg2
		local plines 1.7502237 2.310011 2.5610015 2.81428 3.0565885 3.3473542 3.5598683 3.744844 3.884384 4.293091 4.597276 4.9032465 5.155256 5.8716125 6.493923 7.292919 8.226913 9.598652 11.083196 13.857957 
		global selected village_type age25t64_mn nrooms ethnicity4_m_p_s literacy_mn nrooms_m_p_s ene_wood single_mn married_yn tv age_head literacy_yn ethnicity2_yn tractor_m_d_s hhsize_4 hhsize_m_d_s age25t64_yn pri_com_mn child_1 urb_loghhsize evereduc_share widowed_mn male_yn age1t14_mn radio female_yn
		
		global zvar ene_wood hhsize_4 literacy_yn hhsize_m_d_s age1t14_mn tv tractor_m_d_s pri_com_mn

		global yhat ene_wood

		global yhat2 nrooms_m_p_s tractor_m_d_s nrooms	
									
		local add lnskew
	}
	
	if `i'==8 { //prov8 bcox [21.20]
		local plines 1.7101982 2.3913305 2.752115 3.1095015 3.370617 3.762927 3.9408205 4.404653 4.891807 5.1681495 5.502388 5.8889935 6.244106 6.680393 7.196903 7.748248 8.296319 9.035949 10.685038 14.117536 
		global selected village_type age25t64_mn nrooms ethnicity4_m_p_s literacy_mn nrooms_m_p_s  single_mn married_yn tv age_head  ethnicity2_yn tractor_m_d_s hhsize_4 hhsize_m_d_s age25t64_yn pri_com_mn child_1 urb_loghhsize evereduc_share widowed_mn male_yn   female_yn
		
		global zvar ene_wood hhsize_4 literacy_yn hhsize_m_d_s age1t14_mn tv tractor_m_d_s pri_com_mn
		
		global yhat ene_wood
		
		global yhat2 nrooms_m_p_s tractor_m_d_s nrooms	
		local add bcox
	}	
		
	if `i'==9 { //prov9 bcox [25.73]
		local plines 1.4673167 2.233825 2.455568 2.857896 3.1685795 3.3659315 3.5864985 3.8642993 4.328491 4.738427 5.163048 5.5627845 6.235237 7.117883 7.900112 8.62208 9.772248 12.046762 16.443874 25.549384 
		global selected age25t64_mn agri_land married_head cellphone child_1 child_2 child_3p  motorbike tv everattd_head floor_area floor_area_m_p_s   toilet_flush hhsize_6  linschool_share lsec_abv_head lsec_com_head single_yn wall_mat2_m_p_s
		
		global zvar married_head tv floor_area hhsize_3 nrooms
		
		global yhat linschool_share hhsize_6 tv wall_mat2_m_p_s hhsize_3 married_head nrooms floor_area floor_mat4
		
		global yhat2 tv floor_mat4 married_head floor_area
		local add bcox
	}
	
	if `i'==10 { //prov10 pov [8.15]
		local plines 2.373426 3.4417775 4.3202305 4.955921 5.398733 5.8730955 6.399747 6.748653 7.1017845 7.663399 8.129818 8.49965 9.014228 9.674454 10.481024 11.266717 12.459236 13.960214 15.321242 20.837112 
		global selected hhsize_6 age1t14_yn single_yn motorbike radio male_yn ethnicity3_head lsec_abv_head evereduc_share female_yn nrooms tv hhsize_3
		global zvar hhsize_6 evereduc_share ethnicity3_head
		global yhat ethnicity3_head evereduc_share hhsize_6
		global yhat2 hhsize_6 hhsize_3
		local add 
	}
	
	if `i'==11 { //prov11 pov no [23.76]
		local plines 1.6040276 2.3327473 2.675011 3.0253075 3.3784785 3.6111625 3.890601 4.1995355 4.533955 4.827107 5.186615 5.460564 5.8855875 6.251449 6.800158 7.343632 8.403653 9.281157 11.262985 17.236168 
		global selected married_yn literacy_mn age25t64_head nrooms rur_road_m_d_s single_mn ene_wood male_yn ethnicity2_m_d_s male_head roof_mat1_m_d_s rur_road hhsize_6
		global zvar rur_road single_mn male_yn
		global yhat rur_road_m_d_s rur_road male_yn
		global yhat2 rur_road rur_road_m_d_s male_yn
		local add 
	}
	
	if `i'==12 { //prov12  pov no [24.04]
		local plines 1.8212578 2.3356967 2.6805202 2.9123 3.2083725 3.3938168 3.580118 3.778644 4.0672895 4.2940545 4.564631 4.820513 5.151109 5.49358 5.9033225 6.3954825 7.028063 7.773829 8.932144 13.39082 
		global selected age25t64_mn agri_land married_head cellphone  child_2 child_3p ene_gas   everattd_head floor_area floor_area_m_p_s floor_mat4 hhsize_3 toilet_flush hhsize_6 nrooms linschool_share lsec_abv_head lsec_com_head single_yn wall_mat2_m_p_s
		
		global zvar married_head tv floor_area hhsize_3 nrooms
		
		global yhat linschool_share hhsize_6 tv wall_mat2_m_p_s hhsize_3 married_head nrooms floor_area floor_mat4
		
		global yhat2 tv floor_mat4 married_head floor_area
		local add 
	}
	
	if `i'==13 { //prov13 no [28.44]
		local plines 1.578552 2.1283988 2.436066 2.7552953 3.0581973 3.3142225 3.5768325 3.865926 4.280654 4.5793165 4.891577 5.117779 5.5568075 5.941684 6.641987 7.258986 8.254919 9.346608 11.207833 15.29094 
		global selected  agri_land  child_2 child_3p ene_gas motorbike tv everattd_head floor_area floor_area_m_p_s floor_mat4 hhsize_3 toilet_flush hhsize_6 nrooms linschool_share lsec_abv_head lsec_com_head single_yn wall_mat2_m_p_s
		
		global zvar married_head tv floor_area hhsize_3 nrooms
		
		global yhat linschool_share hhsize_6 tv wall_mat2_m_p_s hhsize_3 married_head nrooms floor_area floor_mat4
		
		global yhat2 tv floor_mat4 married_head floor_area
		local add 
	}
	
	if `i'==14 { //prov14 no [30.47]
		local plines 1.6043942 2.2773587 2.6934083 2.8995875 3.0907153 3.4094485 3.604774 3.7775775 3.965805 4.1831085 4.420539 4.785062 5.075183 5.3713045 5.707411 6.323319 6.825749 7.612287 8.55433 11.512006 
		global selected age15t24_yn   cellphone  toilet_oth_m_p_s  depratio ethnicity1_yn  lsec_abv_head  hhsize_6  literacy_share male_yn single_yn

		global zvar literacy_share
		global yhat urban cellphone literacy_share
		global yhat2 cellphone single_yn male_yn
		local add 
	}
	
	if `i'==15 { //prov15 lnskew [29.8]
		local plines 1.8222713 2.2681755 2.5319027 2.8374787 3.0457498 3.176889 3.3939278 3.6779405 4.0456718 4.2842095 4.6806075 5.0301985 5.383942 5.778846 6.145713 7.0444635 7.941741 9.514161 13.313284 18.10809 
		global selected ene_wood depratio ac married_sm age15t24_yn roof_mat2 age25t64_sm wall_mat3 car rur_road evereduc_share grid_elec toilet_flush nrooms ln_hdage literacy_share gen_elec nat_water bicycle hhsize_2 linschool_share child_1 hhsize_1 pri_com_head widowed_sm hhsize_5 hhsize_4 tractor washmach hhsize_3 pri_com_yn
		global zvar bicycle hhsize_1 child_1 pri_com_yn
		global yhat car
		global yhat2 linschool_share child_1 ln_hdage hhsize_4 evereduc_share
		local add lnskew
	}
	
	if `i'==16 { //prov16 bcox [12.33]
		local plines 2.0780158 2.9209735 3.533759 3.927893 4.285615 4.6370705 4.9548045 5.3175555 5.6687 6.118444 6.44484 6.94898 7.350564 8.036874 8.887898 9.829603 10.80117 12.181184 13.908496 18.891744 
		global selected age15t24_yn   cellphone  toilet_oth_m_p_s computer depratio  roof_mat2 lsec_abv_head hhsize_3 hhsize_6 urban literacy_share  single_yn

		global zvar literacy_share
		global yhat urban cellphone literacy_share
		global yhat2 cellphone single_yn male_yn
		local add bcox
	}
	
	if `i'==17 { //prov17 lnskew [26.75]
		local plines 1.5572934 2.1510205 2.4878905 2.9633172 3.1498072 3.3186885 3.5817322 3.8373893 4.1597425 4.3867465 4.8786625 5.1576335 5.665175 6.0381995 6.5795 7.6342575 8.455335 10.276633 12.332162 20.08118 
		global selected age15t24_yn widowed_yn age65pl_sm   toilet_oth_m_p_s  depratio  roof_mat2 lsec_abv_head hhsize_3 hhsize_6 urban literacy_share male_yn 

		global zvar literacy_share
		global yhat urban cellphone literacy_share
		global yhat2 cellphone single_yn male_yn
		local add lnskew
	}
	
	if `i'==18 { //prov18 lnskew [9.96]
		local plines 2.481735 3.1264432 3.5323675 3.7501755 3.987005 4.16481 4.5944675 4.792183 5.1116835 5.4041705 5.855445 6.212441 6.578988 7.033651 7.414228 8.000027 8.572471 9.894883 12.706736 15.481023 
		global selected ene_wood single_yn hhsize_4 usec_com_mn age15t24_yn male_head cellphone married_yn age_head urb_loghhsize
		global zvar male_head urb_loghhsize hhsize_4
		global yhat 
		global yhat2 male_head hhsize_4 ene_wood
		local add lnskew
	}

					
	*************************
	****** Simulation  ******
	*************************
	* Bring census data
	* Import census into mata file
	global census "$input/survey2018_household_povmap_prov`i'.dta"
	global matadata "$input/Survey_prov`i'.mata"
	
	*global census "$input/census2019_household_povmap_`i'.dta"
	*global matadata "$input/Census_`i'.mata"
	sae data import, varlist($selected $zvar $yhat $yhat2 wta_pov province_s district_s) area(lid2b) uniqid(hhid) datain("$census") dataout("$matadata")

	* Simulation
	use "$input/survey2018_household_povmap_prov`i'.dta", clear	
	gen double newlhs = ln(welf_nat/1000000)	
	
	sae sim h3 newlhs $selected [aw=personweight],  area(lid2b) uniqid(hhid) lny `add' ///
		matin($matadata) zvar($zvar) yhat($yhat) yhat2($yhat2) ///
		mcrep(100) bsrep(0) pwcensus(wta_pov) indicators(FGT0) pline(`plines') aggids(4) seed(`seed')
		
	li, sep(0)
	
	char _dta[selected]  	$selected
	char _dta[zvar] 		$zvar
	char _dta[yhat] 		$yhat
	char _dta[yhat2] 		$yhat2

	saveold "$results\survey_res_20prov_`i'", replace
	
	mat list r(coef)
	outreg2  bOLS bGLS using "$results\survey_prov_`i'.xls", replace
	
	noi dis "End - prov `i' - `mod' - `add'"
	cap log close
		
} //loop for each province i
