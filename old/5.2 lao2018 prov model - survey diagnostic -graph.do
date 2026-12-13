//combine and compare results
//survey into survey for diagnostic (province level)

clear all
set more off
global path \\wbgfscifs01\GPWG-GMD\Datalib\Minh\lao\
global input $path
global results $path\\results\\prov\\
global do $path
global figs $results\\figures
tempfile dataall
save `dataall', replace emptyok

forv i=1(1)18 { //change it here if we want to run one region at a time
   
	cap use "$results\survey_res_20prov_`i'", clear
	if _rc==0 {							
		keep avg_fgt0_*
		xpose, clear varname
		ren v1 pov_est
		replace pov_est = pov_est*100
		ren _varname plines
		replace plines = subinstr( plines,"avg_fgt0_","",.)
		replace plines = subinstr( plines,"_",".",.)
		destring plines, replace
		sort plines
		gen percentile = _n
		gen reg = `i'
		gen lvl = 0	
		append using `dataall'
		save `dataall', replace
	} //rc			
} //forv

use `dataall', clear
merge m:1 reg percentile using "$path\lao_povlines2_prov.dta" , keepus(pov_actual)
drop _merge

gen double bias = abs(pov_actual - pov_est)
gen double rse = (bias/pov_actual)*100

la def reg 1 "1-Vientiane Capital" 2 "2-Phongsaly" 3 "3-Luangnamtha" 4 "4-Oudomxay" 5 "5-Bokeo" 6 "6-Luangprabang" 7 "7-Huaphanh" 8 "8-Xayaboury" 9 "9-Xienkhuang" 10 "10-Vientiane Pro" 11 "11-Borikhamxay" 12 "12-Khammuane" 13 "13-Savanakhet" 18 "18-Xaysomboune" 14 "14-Saravane" 15 "15-Sekong" 16 "16-Champasack" 17 "17-Attapeu"

la val reg reg
saveold "$results\survey_prov_bias_rseall_results.dta", replace
export excel using "$results\survey_prov_bias_rseall_results.xlsx", replace firstrow(variables)

//RSE/Bias final graph
import excel "$results\survey_prov_bias_rseall_results.xlsx" , clear first

la var percentile "Percentile of the distribution where poverty line falls"
la var rse "Percentage points differences"
la var bias "Absolute empirial bias"

twoway  (line rse percentile , sort lpattern(solid)) if rse<50,  graphregion(color(white)) xsize(9) ysize(6) by(reg) 

graph save "$figs\survey_prov_plines_rse_final", replace
graph export "$figs\survey_prov_plines_rse_final.png", as(png) replace
	
twoway  (line bias percentile , sort lpattern(solid)) if rse<50,  graphregion(color(white)) xsize(9) ysize(6) by(reg) 

graph save "$figs\survey_prov_plines_bias_final", replace
graph export "$figs\survey_prov_plines_bias_final.png", as(png) replace
