//lao_getpline_percentile_dist_prov.do
clear
set more off
//for 2020 data, determine the pov line at different points of the distributions
*global mth stepwise
*global mth vselect

global dpath "\\wbgfscifs01\GPWG-GMD\Datalib\Minh\lao\"
global survey "$dpath\survey2018_household_povmap.dta"
global census "$dpath\census2015_household_povmap.dta"
tempfile datax
save `datax', replace emptyok

cap mat drop povlines
forv i=1(1)18 {
	//by province
	use "$dpath/survey2018_household_povmap_prov`i'.dta", clear
	ren welf_nat welf_nat_old
	gen double welf_nat = welf_nat_old/1000000
	local thelines
	foreach j of numlist 1(5)99 {
	*foreach j of numlist 0.1 1 10(10)90 99 {
		_pctile welf_nat [aw=wta_pov] , p(`j')
		local ln = r(r1)
		local thelines `thelines' `ln'
		local linea = subinstr("`ln'",".","_",.)
		gen fgt0_`linea' = welf_nat < `ln'
	}	
	
	global pline`i' `thelines'
	collapse (mean) fgt0_* [aw=wta_pov]
	xpose, clear varname
	clonevar plines = _varname
	replace plines = subinstr(plines, "fgt0_","",.)
	replace plines = subinstr(plines, "_",".",.)
	destring plines, replace
	sort plines
	gen percentile = _n
	ren v1 pov_actual
	replace pov_actual = pov_actual*100
	gen reg = `i'
	drop _varname
	append using `datax'
	save `datax', replace
}
use `datax', clear
saveold "$dpath\lao_povlines2_prov", replace 
