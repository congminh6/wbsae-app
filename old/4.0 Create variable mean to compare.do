//Create mean tables
//means at the regional level

global datain  \\wbgfscifs01\GPWG-GMD\Datalib\Minh\lao\
global results \\wbgfscifs01\GPWG-GMD\Datalib\Minh\lao\Results\

//for national
use "$datain/survey2018_household_povmap.dta", clear
	cap drop *_d_s *_p_s
	ds3,num
	local vlist = r(varlist)
	collapse (mean) `vlist' [aw=wta_pov]
	xpose, clear varname
	ren v1 sur_mean
	tempfile datam
	save `datam', replace
	
	use "$datain/census2015_household_povmap.dta", clear
	cap drop *_d_s *_p_s
	ds3,num
	local vlist = r(varlist)	
	collapse (mean) `vlist' 
	xpose, clear varname
	ren v1 cen_mean
	
	merge 1:1 _varname using `datam'
	ta _merge
	
	gen pct_diff = (abs(cen_mean - sur_mean)/cen_mean)*100 if cen_mean~=. & sur_mean~=.
	noi dis "Difference under under 1%"
	li _varname cen_mean sur_mean pct_diff if pct_diff<=1
	
	noi dis "Difference under under 5%"
	li _varname cen_mean sur_mean pct_diff  if pct_diff<=5
	
	noi dis "Difference under under 10%"
	li _varname cen_mean sur_mean pct_diff  if pct_diff<=10
	
	*save `datam', replace
	save "$results\comp_means_nat", replace
	
	// get the list to Excel at different pct points
	tempfile datalist
	local lvl 1 5 10 15
	local a = 1
	foreach lv of local lvl {
		if `a'==1 {
			use "$results\comp_means_nat" , clear
			keep if pct_diff <=`lv'
			gen pct_`lv' = "x"
			drop _merge
			save `datalist', replace
		}
		else {
			use "$results\comp_means_nat" , clear
			keep if pct_diff <=`lv'
			gen pct_`lv' = "x"
			drop _merge
			merge 1:1 _varname using `datalist'
			drop _m
			save `datalist', replace
		}
		local a = `a' + 1
	}
	use `datalist', clear
	
	local vdrop lid2b region 
	foreach vr of local vdrop {
		drop if _varname=="`vr'"
	}

	order _varname cen_mean sur_mean pct_diff 
	export excel using "$results\comp_variables",  sh("National", replace) firstrow(var)
	
//by region
forv i=1(1)4 {
	use "$datain/survey2018_household_povmap_`i'.dta", clear
	cap drop *_d_s *_p_s
	ds3,num
	local vlist = r(varlist)	
	collapse (mean) `vlist' [aw=wta_pov]
	xpose, clear varname
	ren v1 sur_mean
	tempfile datam
	save `datam', replace
	
	use "$datain/census2015_household_povmap_`i'.dta", clear
	cap drop *_d_s *_p_s
	ds3,num
	local vlist = r(varlist)	
	collapse (mean) `vlist' 
	xpose, clear varname
	ren v1 cen_mean
	
	merge 1:1 _varname using `datam'
	ta _merge
	
	gen pct_diff = (abs(cen_mean - sur_mean)/cen_mean)*100 if cen_mean~=. & sur_mean~=.
	noi dis "Difference under under 1%"
	li _varname cen_mean sur_mean pct_diff if pct_diff<=1
	
	noi dis "Difference under under 5%"
	li _varname cen_mean sur_mean pct_diff  if pct_diff<=5
	
	noi dis "Difference under under 10%"
	li _varname cen_mean sur_mean pct_diff  if pct_diff<=10
	
	*save `datam', replace
	save "$results\comp_means_`i'", replace
	
	// get the list to Excel at different pct points
	tempfile datalist
	local lvl 1 5 10 15
	local a = 1
	foreach lv of local lvl {
		if `a'==1 {
			use "$results\comp_means_`i'" , clear
			keep if pct_diff <=`lv'
			gen pct_`lv' = "x"
			drop _merge
			save `datalist', replace
		}
		else {
			use "$results\comp_means_`i'" , clear
			keep if pct_diff <=`lv'
			gen pct_`lv' = "x"
			drop _merge
			merge 1:1 _varname using `datalist'
			drop _m
			save `datalist', replace
		}
		local a = `a' + 1
	}
	use `datalist', clear
	
	local vdrop lid2b region 
	foreach vr of local vdrop {
		drop if _varname=="`vr'"
	}

	order _varname cen_mean sur_mean pct_diff 
	export excel using "$results\comp_variables",  sh("Region `i'", replace) firstrow(var)
}


//provinces
forv i=2(1)18 {
	use "$datain/survey2018_household_povmap_prov`i'.dta", clear
	cap drop *_d_s *_p_s
	ds3,num
	local vlist = r(varlist)	
	collapse (mean) `vlist' [aw=wta_pov]
	xpose, clear varname
	ren v1 sur_mean
	tempfile datam
	save `datam', replace
	
	use "$datain/census2015_household_povmap_prov`i'.dta", clear
	cap drop *_d_s *_p_s
	ds3,num
	local vlist = r(varlist)	
	collapse (mean) `vlist' 
	xpose, clear varname
	ren v1 cen_mean
	
	merge 1:1 _varname using `datam'
	ta _merge
	
	gen pct_diff = (abs(cen_mean - sur_mean)/cen_mean)*100 if cen_mean~=. & sur_mean~=.
	noi dis "Difference under under 1%"
	li _varname cen_mean sur_mean pct_diff if pct_diff<=1
	
	noi dis "Difference under under 5%"
	li _varname cen_mean sur_mean pct_diff  if pct_diff<=5
	
	noi dis "Difference under under 10%"
	li _varname cen_mean sur_mean pct_diff  if pct_diff<=10
	
	*save `datam', replace
	save "$results\comp_means_prov`i'", replace
	
	// get the list to Excel at different pct points
	tempfile datalist
	local lvl 1 5 10 15
	local a = 1
	foreach lv of local lvl {
		if `a'==1 {
			use "$results\comp_means_prov`i'" , clear
			keep if pct_diff <=`lv'
			gen pct_`lv' = "x"
			drop _merge
			save `datalist', replace
		}
		else {
			use "$results\comp_means_prov`i'" , clear
			keep if pct_diff <=`lv'
			gen pct_`lv' = "x"
			drop _merge
			merge 1:1 _varname using `datalist'
			drop _m
			save `datalist', replace
		}
		local a = `a' + 1
	}
	use `datalist', clear
	
	local vdrop lid2b region 
	foreach vr of local vdrop {
		drop if _varname=="`vr'"
	}

	order _varname cen_mean sur_mean pct_diff 
	export excel using "$results\comp_variables_prov",  sh("Province `i'", replace) firstrow(var)
}
