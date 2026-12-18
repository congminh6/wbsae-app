* Native diagnostic checks after sae model lmm, ebest. Requires Stata 16+.
* Simulations and random area folds differ from Python because the RNGs differ.
tempvar wb_sample wb_weight wb_fold
quietly generate byte `wb_sample' = e(sample)
if "`wb_weightvar'" == "" quietly generate double `wb_weight' = 1
else quietly generate double `wb_weight' = `wb_weightvar'
quietly count if `wb_sample' & (missing(`wb_weight') | `wb_weight' <= 0)
if r(N) {
    display as error "Model checks require finite, positive survey weights."
    exit 459
}
quietly generate double `wb_fold' = .
capture frame drop wb_census
frame create wb_census
frame wb_census: use "`census_dta'", clear
foreach f in wb_normality wb_predictions wb_twentile wb_normal_y wb_normal_eps wb_normal_eta {
    capture frame drop `f'
    frame create `f'
}

capture mata: mata drop wbck_*()
mata:
real matrix wbck_stats(real colvector x)
{
    real scalar n, v, sk, ku, jb, jbp
    x = select(x, x :< .)
    n = rows(x)
    sk = ku = jb = .
    if (n >= 3) {
        v = mean((x :- mean(x)):^2)
        if (v > 0) {
            sk = mean(((x :- mean(x)):/sqrt(v)):^3)
            ku = mean(((x :- mean(x)):/sqrt(v)):^4) - 3
            if (n >= 8) jb = n*(sk^2/6 + ku^2/24)
        }
    }
    jbp = .
    if (jb < .) jbp = exp(-jb/2)
    return((n, sk, ku, jb, jbp))
}

void wbck_frame(string scalar frame, string scalar vars, real matrix values)
{
    string scalar original
    original = st_framecurrent()
    st_framecurrent(frame)
    st_addvar("double", tokens(vars))
    st_addobs(rows(values))
    st_store(., tokens(vars), values)
    st_framecurrent(original)
}

real colvector wbck_bins(real colvector x, real colvector w)
{
    real colvector ix, c, g
    ix = order((x, (1::rows(x))), (1, 2))
    c = runningsum(w[ix]):/sum(w)
    g = J(rows(x), 1, .)
    g[ix] = colmin((floor(c:*100 :- 1e-9):+1, J(rows(x),1,100))')'
    return(g)
}

real colvector wbck_lines(real colvector y, real colvector w)
{
    real colvector ix, c, x, out
    real scalar j, k, q
    ix = order((y, w, (1::rows(y))), (1, 2, 3))
    x = y[ix]
    c = runningsum(w[ix]):/sum(w)
    out = J(19,1,.)
    for (j=1; j<=19; j++) {
        q = j/20
        k = 1
        while (k < rows(c) & c[k] < q) k++
        if (k == 1) out[j] = x[1]
        else out[j] = x[k-1] + (x[k]-x[k-1])*(q-c[k-1])/(c[k]-c[k-1])
    }
    return(out)
}

real colvector wbck_sim(real colvector mu, real colvector area, real colvector w,
                         real colvector means, real colvector sds, real scalar eps,
                         real colvector lines, real scalar reps)
{
    real matrix info
    real colvector eta, draw, totals
    real scalar i, j, k
    info = panelsetup(area, 1)
    totals = J(rows(lines),1,0)
    for (i=1; i<=reps; i++) {
        eta = means + sds:*rnormal(rows(info),1,0,1)
        draw = mu + sqrt(eps):*rnormal(rows(mu),1,0,1)
        for (k=1; k<=rows(info); k++)
            draw[|info[k,1]\info[k,2]|] = draw[|info[k,1]\info[k,2]|] :+ eta[k]
        for (j=1; j<=rows(lines); j++) totals[j] = totals[j] + sum(w:*(draw:<lines[j]))/sum(w)
    }
    return(totals:/reps)
}

void wbck_start(string scalar sample, string scalar yvar, string scalar weight,
                string scalar area, string scalar fold, string scalar cenweight)
{
    external allest, wbck_lines_value, wbck_in_value, wbck_actual, wbck_out_total, wbck_out_weight
    real matrix loc, sx, cx, b, info, tab, norm
    real colvector y, w, a, eps, xb, wc, xc, valid, gs, gc, z, ord, av, foldid
    string matrix stripes
    string rowvector names, vars
    string scalar original
    real scalar j, sd, ng, k

    loc = *allest[4,3]
    eps = *allest[4,4]
    if (cols(loc)!=3 | rows(eps)!=sum(st_data(.,sample))) {
        errprintf("The SAE package did not expose the expected EB residuals.\n")
        _error(459)
    }
    y = st_data(., yvar, sample)
    w = st_data(., weight, sample)
    a = st_data(., area, sample)
    b = st_matrix("e(b_gls)")'
    stripes = st_matrixcolstripe("e(b_gls)")
    names = stripes[,2]'
    vars = select(names, names :!= "_cons")
    sx = st_data(., vars, sample)
    xb = sx*b[|1\rows(b)-1|] :+ b[rows(b)]
    norm = wbck_stats(y) \ wbck_stats(eps) \ wbck_stats(loc[,2])
    wbck_frame("wb_normality", "n skew kurt jarque_bera jb_p", norm)
    wbck_frame("wb_normal_y", "value", y)
    wbck_frame("wb_normal_eps", "value", eps)
    wbck_frame("wb_normal_eta", "value", loc[,2])

    original = st_framecurrent()
    st_framecurrent("wb_census")
    cx = st_data(., vars)
    wc = cenweight=="" ? J(rows(cx),1,1) : st_data(., cenweight)
    st_framecurrent(original)
    valid = rowsum(cx:>=.) :== 0
    cx = select(cx, valid)
    wc = select(wc, valid)
    if (rows(cx)==0 | any(wc:<=0) | any(wc:>=.)) {
        errprintf("Prediction checks require census rows with finite, positive weights.\n")
        _error(459)
    }
    xc = cx*b[|1\rows(b)-1|] :+ b[rows(b)]
    gs = wbck_bins(xb,w)
    gc = wbck_bins(xc,wc)
    sd = sqrt(sum(w:*(xb:-sum(w:*xb)/sum(w)):^2)/(sum(w)-sum(w:^2)/sum(w)))
    tab = J(100,7,.)
    for (j=1; j<=100; j++) {
        tab[j,1] = j
        z = select(xb,gs:==j)
        if (rows(z)) {
            tab[j,2] = mean(z)
            if (rows(z)>1) tab[j,3] = sqrt(mean((z:-mean(z)):^2))
        }
        z = select(xc,gc:==j)
        if (rows(z)) {
            tab[j,4] = mean(z)
            if (rows(z)>1) tab[j,5] = sqrt(mean((z:-mean(z)):^2))
        }
        tab[j,6] = tab[j,4]-tab[j,2]
        tab[j,7] = tab[j,6]/sd
    }
    wbck_frame("wb_predictions", "quantile survey_mean survey_sd census_mean census_sd gap gap_in_sd", tab)

    wbck_lines_value = wbck_lines(y,w)
    wbck_actual = J(19,1,.)
    for (j=1; j<=19; j++) wbck_actual[j] = sum(w:*(y:<wbck_lines_value[j]))/sum(w)
    if (st_numscalar("e(eps_var)") < 0 | missing(st_numscalar("e(eps_var)"))) {
        errprintf("Cannot simulate checks with an invalid household variance.\n")
        _error(459)
    }
    wbck_in_value = wbck_sim(xb,a,w,loc[,2],sqrt(colmax((loc[,3],J(rows(loc),1,0))')'),
                              st_numscalar("e(eps_var)"),wbck_lines_value,50)
    wbck_out_total = J(19,1,0)
    wbck_out_weight = 0
    info = panelsetup(a,1)
    ng = min((10,rows(info)))
    if (ng < 2) {
        errprintf("Out-of-sample checks need at least two areas.\n")
        _error(459)
    }
    ord = order(runiform(rows(info),1),1)
    av = J(rows(info),1,.)
    for (j=1; j<=rows(info); j++) av[ord[j]] = mod(j-1,ng)
    foldid = J(rows(a),1,.)
    for (k=1; k<=rows(info); k++) foldid[|info[k,1]\info[k,2]|] = J(info[k,2]-info[k,1]+1,1,av[k])
    st_store(selectindex(st_data(.,sample)), fold, foldid)
    st_numscalar("wbck_folds",ng)
}

void wbck_fold(string scalar sample, string scalar fold, real scalar k,
               string scalar weight, string scalar area)
{
    external wbck_lines_value, wbck_out_total, wbck_out_weight
    real matrix x, b, info
    real colvector use, a, w, mu, shares
    string matrix stripes
    string rowvector names, vars
    real scalar eta, eps
    use = (st_data(.,sample):==1) :& (st_data(.,fold):==k)
    a = select(st_data(.,area),use)
    w = select(st_data(.,weight),use)
    b = st_matrix("e(b_gls)")'
    stripes = st_matrixcolstripe("e(b_gls)")
    names = stripes[,2]'
    vars = select(names, names :!= "_cons")
    x = select(st_data(.,vars),use)
    mu = x*b[|1\rows(b)-1|] :+ b[rows(b)]
    eta = st_numscalar("e(eta_var)")
    eps = st_numscalar("e(eps_var)")
    if (missing(eta) | missing(eps) | eps < 0) {
        errprintf("Fold %g has invalid variance estimates.\n", k)
        _error(459)
    }
    info = panelsetup(a,1)
    shares = wbck_sim(mu,a,w,J(rows(info),1,0),J(rows(info),1,sqrt(max((eta,0)))),
                      eps,wbck_lines_value,50)
    wbck_out_total = wbck_out_total + shares:*sum(w)
    wbck_out_weight = wbck_out_weight + sum(w)
}

void wbck_finish()
{
    external wbck_lines_value, wbck_in_value, wbck_actual, wbck_out_total, wbck_out_weight
    real colvector p, actual, ins, out
    p = (1::19):*5
    actual = wbck_actual:*100
    ins = wbck_in_value:*100
    out = wbck_out_weight > 0 ? wbck_out_total:/wbck_out_weight:*100 : J(19,1,.)
    wbck_frame("wb_twentile",
      "percentile line_model_scale survey_pct in_sample_pct out_of_sample_pct in_sample_diff_pp out_of_sample_diff_pp in_sample_diff_rel_pct out_of_sample_diff_rel_pct",
      (p,wbck_lines_value,actual,ins,out,ins-actual,out-actual,
       100:*(ins-actual):/actual,100:*(out-actual):/actual))
}
end

set seed 20261205
mata: wbck_start("`wb_sample'", "`wb_y'", "`wb_weight'", "`wb_area'", "`wb_fold'", "`wb_census_weight'")
frame wb_normality: generate str32 variable = ""
frame wb_normality: replace variable = "Welfare (model scale)" in 1
frame wb_normality: replace variable = "Household residuals" in 2
frame wb_normality: replace variable = "Area effects" in 3
frame wb_normality: generate double shapiro_w = .
frame wb_normality: generate double shapiro_p = .
frame wb_normality: generate byte subsample = 0
local wb_row 0
foreach kind in y eps eta {
    local ++wb_row
    frame wb_normal_`kind': quietly count
    local wb_n = r(N)
    if `wb_n' > 5000 {
        frame wb_normal_`kind': quietly sample 5000, count
        frame wb_normality: replace subsample = 1 in `wb_row'
    }
    if `wb_n' >= 8 {
        capture frame wb_normal_`kind': quietly swilk value
        local wb_rc = _rc
        if `wb_rc' display as error "Shapiro-Wilk test failed for `kind' (Stata error `wb_rc')."
        else {
            local wb_w = r(W)
            local wb_p = r(p)
            frame wb_normality: replace shapiro_w = `wb_w' in `wb_row'
            frame wb_normality: replace shapiro_p = `wb_p' in `wb_row'
        }
    }
    if `wb_n' >= 3 {
        frame wb_normal_`kind': quietly summarize value
        if r(sd) > 0 & r(sd) < . {
            frame wb_normal_`kind': histogram value, normal name(wb_hist_`kind', replace) title("`kind': distribution")
            graph save wb_hist_`kind' "`wb_prefix'_hist_`kind'.gph", replace
            frame wb_normal_`kind': qnorm value, name(wb_qq_`kind', replace) title("`kind': Q-Q")
            graph save wb_qq_`kind' "`wb_prefix'_qq_`kind'.gph", replace
            frame wb_normal_`kind': pnorm value, name(wb_pp_`kind', replace) title("`kind': P-P")
            graph save wb_pp_`kind' "`wb_prefix'_pp_`kind'.gph", replace
        }
    }
}
local wb_used 0
local wb_failed 0
local wb_last = scalar(wbck_folds)-1
forvalues k = 0/`wb_last' {
    capture quietly sae model lmm `wb_y' `wb_covariates' if `wb_sample' & `wb_fold' != `k' ///
        [aw=`wb_weight'], area(`wb_area') varest(`wb_varest')
    local wb_rc = _rc
    if `wb_rc' {
        local ++wb_failed
        display as error "Out-of-sample fold `k' failed (Stata error `wb_rc')."
        continue
    }
    capture noisily mata: wbck_fold("`wb_sample'", "`wb_fold'", `k', "`wb_weight'", "`wb_area'")
    local wb_rc = _rc
    if `wb_rc' {
        local ++wb_failed
        display as error "Out-of-sample fold `k' could not be simulated (Stata error `wb_rc')."
        continue
    }
    local ++wb_used
}
mata: wbck_finish()
display "Out-of-sample folds used: `wb_used'; failed: `wb_failed'"
display "Normality: rows are welfare, household residuals, and area effects."
frame wb_normality: list, noobs
frame wb_predictions: list, noobs
frame wb_twentile: list, noobs
frame wb_normality: export delimited using "`wb_prefix'_normality.csv", replace
frame wb_predictions: export delimited using "`wb_prefix'_predictions.csv", replace
frame wb_twentile: export delimited using "`wb_prefix'_twentile.csv", replace
frame wb_predictions: twoway (line survey_mean quantile) (line census_mean quantile), ///
    name(wb_prediction_plot, replace) title("Survey and census predictions")
graph save wb_prediction_plot "`wb_prefix'_predictions.gph", replace
frame wb_twentile: twoway (line in_sample_diff_pp percentile) (line out_of_sample_diff_pp percentile), ///
    name(wb_twentile_plot, replace) title("Twentile differences (percentage points)")
graph save wb_twentile_plot "`wb_prefix'_twentile.gph", replace
frame wb_twentile: twoway (line in_sample_diff_rel_pct percentile) (line out_of_sample_diff_rel_pct percentile), ///
    name(wb_twentile_relative, replace) title("Twentile differences (relative percent)")
graph save wb_twentile_relative "`wb_prefix'_twentile_relative.gph", replace
