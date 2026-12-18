* Selection uses the same complete survey sample and adjusted-R-squared VIF as the Studio.
capture program drop wb_score
program define wb_score, rclass
    syntax varlist(min=1 numeric) [if], WVar(varname)
    marksample sample
    gettoken dependent covariates : varlist
    quietly regress `dependent' `covariates' if `sample' [aw=`wvar']
    local k : word count `covariates'
    local k = `k' + 1
    if e(rank) != `k' {
        display as error "Selection model has collinear covariates."
        exit 459
    }
    local n = e(N)
    local r2 = e(r2)
    local rank = e(rank)
    tempvar resid wr2 lw
    quietly predict double `resid' if e(sample), residuals
    quietly generate double `wr2' = `wvar' * `resid'^2 if e(sample)
    quietly summarize `wr2', meanonly
    local rss = r(sum)
    quietly generate double `lw' = ln(`wvar') if e(sample)
    quietly summarize `lw', meanonly
    local ll = -.5*`n'*(ln(2*_pi)+ln(`rss'/`n')+1) + .5*r(sum)
    local aic = -2*`ll' + 2*`rank'
    return scalar aic = `aic'
    return scalar aicc = `aic' + 2*`k'*(`k'+1)/max(`n'-`k'-1,1)
    return scalar bic = -2*`ll' + ln(`n')*`rank'
    return scalar adj_r2 = 1-(1-`r2')*(`n'-1)/max(`n'-`k',1)
end

capture program drop wb_select
program define wb_select, rclass
    syntax varlist(min=2 numeric), AREA(varname numeric) METHOD(string) PR(real) ///
        VIFLimit(real) METRIC(string) VAREST(string) [WEIGHT(varname numeric)]
    gettoken dependent candidates : varlist
    tempvar sample w
    quietly generate byte `sample' = !missing(`dependent', `area')
    if "`weight'" == "" quietly generate double `w' = 1
    else quietly generate double `w' = `weight'
    markout `sample' `candidates' `w'
    quietly count if `sample' & (`w' <= 0 | missing(`w'))
    if r(N) {
        display as error "Stata selection requires finite, positive survey weights."
        exit 459
    }
    local keep `candidates'
    while `: word count `keep'' > 1 {
        local highest = -1
        local remove
        foreach v of local keep {
            local others : list keep - v
            quietly regress `v' `others' if `sample' [aw=`w']
            local vif = 1/(1-e(r2_a))
            if missing(`vif') {
                display as error "Cannot compute VIF for `v'."
                exit 459
            }
            if `vif' > `highest' {
                local highest = `vif'
                local remove `v'
            }
        }
        if `highest' <= `viflimit' continue, break
        local keep : list keep - remove
        display "VIF screening removed `remove' (VIF " %9.4f `highest' ")"
    }
    local selected
    local zvars
    local yhat
    local yhat2
    if inlist("`method'", "stepwise_backward", "sae_auto") {
        local selected `keep'
        local limit = `pr'/100
        if "`method'" == "sae_auto" local limit = .20
        while "`selected'" != "" {
            quietly regress `dependent' `selected' if `sample' [aw=`w']
            local highest = `limit'
            local remove
            foreach v of local selected {
                local p = 2*ttail(e(df_r), abs(_b[`v']/_se[`v']))
                if `p' < . & `p' > `highest' {
                    local highest = `p'
                    local remove `v'
                }
            }
            if "`remove'" == "" continue, break
            local selected : list selected - remove
            display "Backward p-value selection removed `remove'"
        }
        if "`method'" == "sae_auto" {
            if "`selected'" == "" {
                display as error "No variables remain after backward p-value selection."
                exit 459
            }
            preserve
            quietly keep if `sample'
            wb_auto_alpha `dependent' `selected', area(`area') weight(`w') ///
                pr(`pr') viflimit(`viflimit') varest(`varest')
            local zvars `r(zvarlist)'
            local yhat `r(yhatlist)'
            local yhat2 `r(yhat2list)'
            restore
            local opts
            if "`zvars'" != "" local opts `opts' zvar(`zvars')
            if "`yhat'" != "" local opts `opts' yhat(`yhat')
            if "`yhat2'" != "" local opts `opts' yhat2(`yhat2')
            while "`selected'" != "" {
                quietly sae model lmm `dependent' `selected' if `sample' [aw=`w'], ///
                    area(`area') varest(`varest') new ebest `opts'
                local highest = `pr'/100
                local remove
                foreach v of local selected {
                    local p = 2*normal(-abs(_b[`v']/_se[`v']))
                    if `p' < . & `p' > `highest' {
                        local highest = `p'
                        local remove `v'
                    }
                }
                if "`remove'" == "" continue, break
                local selected : list selected - remove
                display "Final GLS selection removed `remove'"
            }
        }
    }
    else if "`method'" == "stepwise_forward" {
        local remaining `keep'
        while "`remaining'" != "" {
            local best = .
            local add
            foreach v of local remaining {
                quietly regress `dependent' `selected' `v' if `sample' [aw=`w']
                local p = 2*ttail(e(df_r), abs(_b[`v']/_se[`v']))
                if `p' < `best' | (`p' == `best' & "`v'" < "`add'") {
                    local best = `p'
                    local add `v'
                }
            }
            if "`add'" == "" | `best' >= `pr'/100 continue, break
            local selected `selected' `add'
            local remaining : list remaining - add
            display "Forward p-value selection added `add'"
        }
    }
    else if inlist("`method'", "aic_backward", "aic_forward", "vselect_backward", "vselect_forward") {
        local backward = strpos("`method'", "backward") > 0
        if `backward' local selected `keep'
        else local remaining `keep'
        while 1 {
            if `backward' {
                if `: word count `selected'' <= 1 continue, break
                local options `selected'
            }
            else {
                if "`remaining'" == "" continue, break
                local options `remaining'
            }
            local best = .
            local chosen
            foreach v of local options {
                if `backward' local trial : list selected - v
                else local trial `selected' `v'
                quietly wb_score `dependent' `trial' if `sample', wvar(`w')
                if r(aic) < `best' | (r(aic) == `best' & "`v'" < "`chosen'") {
                    local best = r(aic)
                    local chosen `v'
                }
            }
            if "`selected'" != "" {
                quietly wb_score `dependent' `selected' if `sample', wvar(`w')
                if `best' >= r(aic) continue, break
            }
            if `backward' local selected : list selected - chosen
            else {
                local selected `selected' `chosen'
                local remaining : list remaining - chosen
            }
            display "AIC selection changed `chosen'"
        }
    }
    else if "`method'" == "vselect_best" {
        local nvars : word count `keep'
        if `nvars' > 25 {
            local capped
            forvalues i = 1/25 {
                local v : word `i' of `keep'
                local capped `capped' `v'
            }
            local keep `capped'
            local nvars = 25
            display as text "Best-subset candidates capped at 25."
        }
        if !inlist("`metric'", "aic", "aicc", "bic", "adj_r2") local metric aic
        local best = .
        local last = 2^`nvars'-1
        forvalues mask = 1/`last' {
            local trial
            forvalues i = 1/`nvars' {
                if mod(floor(`mask'/2^(`i'-1)),2) {
                    local v : word `i' of `keep'
                    local trial `trial' `v'
                }
            }
            quietly wb_score `dependent' `trial' if `sample', wvar(`w')
            local score = r(`metric')
            if "`metric'" == "adj_r2" local score = -`score'
            if `score' < `best' {
                local best = `score'
                local selected `trial'
            }
        }
    }
    else {
        display as error "Unknown selection method: `method'"
        exit 198
    }
    display "Selected welfare covariates: `selected'"
    display "Alpha variables: `zvars'"
    display "Prediction interactions: `yhat'"
    display "Squared prediction interactions: `yhat2'"
    return local xvarlist `selected'
    return local zvarlist `zvars'
    return local yhatlist `yhat'
    return local yhat2list `yhat2'
end

capture program drop wb_auto_alpha
program define wb_auto_alpha, rclass
    syntax varlist(min=2 numeric), AREA(varname numeric) WEIGHT(varname numeric) ///
        PR(real) VIFLimit(real) VAREST(string)
    gettoken dependent candidates : varlist
    local remaining : list sort candidates
    set seed 123456789
    while "`remaining'" != "" {
        quietly _rmcoll `remaining', forcedrop
        local remaining `r(varlist)'
        quietly wb_select `dependent' `remaining', area(`area') weight(`weight') ///
            method(stepwise_backward) pr(`pr') viflimit(`viflimit') metric(aic) varest(`varest')
        local beta `r(xvarlist)'
        if "`beta'" == "" {
            display as error "Automatic selection found no welfare covariates."
            exit 459
        }
        quietly regress `dependent' `beta' [aw=`weight']
        tempvar xb fake
        quietly predict double `xb' if e(sample), xb
        local first
        local second
        local n 0
        foreach v of local beta {
            local ++n
            tempvar firstvar secondvar
            quietly generate double `firstvar' = `v'*`xb'
            quietly generate double `secondvar' = `v'*`xb'^2
            local base`n' `v'
            local first`n' `firstvar'
            local second`n' `secondvar'
            local first `first' `firstvar'
            local second `second' `secondvar'
        }
        quietly generate double `fake' = runiform()
        tempname prefix
        local prefix = lower("`prefix'")
        quietly sae model lmm `dependent' `beta' [aw=`weight'], area(`area') ///
            varest(`varest') zvar(`fake') alfatest(`prefix')
        local alphay `prefix'_alfa
        quietly _rmcoll `beta' `first' `second' if !missing(`alphay'), forcedrop
        local candidates `r(varlist)'
        if "`candidates'" == "" {
            display as error "Automatic selection found no usable alpha candidates."
            exit 459
        }
        quietly stepwise, pr(`=`pr'/100'): regress `alphay' `candidates' [aw=`weight']
        local chosen : colnames e(b)
        local zvars
        local yhat
        local yhat2
        forvalues i = 1/`n' {
            local v `base`i''
            local f `first`i''
            local s `second`i''
            local found : list v in chosen
            if `found' local zvars `zvars' `v'
            local found : list f in chosen
            if `found' local yhat `yhat' `v'
            local found : list s in chosen
            if `found' local yhat2 `yhat2' `v'
        }
        local opts
        if "`zvars'" != "" local opts `opts' zvar(`zvars')
        if "`yhat'" != "" local opts `opts' yhat(`yhat')
        if "`yhat2'" != "" local opts `opts' yhat2(`yhat2')
        quietly sae model lmm `dependent' `beta' [aw=`weight'], area(`area') varest(`varest') `opts'
        local highest = `pr'/100
        local remove
        foreach v of local beta {
            local p = 2*normal(-abs(_b[`v']/_se[`v']))
            if `p' < . & `p' > `highest' {
                local highest = `p'
                local remove `v'
            }
        }
        quietly drop `xb' `fake' `first' `second' `prefix'_alfa `prefix'_xb
        if "`remove'" == "" {
            return local zvarlist `zvars'
            return local yhatlist `yhat'
            return local yhat2list `yhat2'
            exit
        }
        local remaining : list remaining - remove
        display "Automatic alpha selection removed `remove'"
    }
    display as error "No welfare covariates remain in automatic selection."
    exit 459
end
