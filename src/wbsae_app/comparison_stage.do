* Native weighted comparison. Requires Stata 16 or newer for frames.
capture frame drop wb_census
frame create wb_census
frame wb_census: use "`census_dta'", clear
capture frame drop wb_comparison
frame create wb_comparison
frame wb_comparison: generate str32 variable = ""
frame wb_comparison: generate str24 domain = ""
frame wb_comparison: generate str12 kind = ""
frame wb_comparison: generate double n_survey = .
frame wb_comparison: generate double n_eff = .
frame wb_comparison: generate double mean_survey = .
frame wb_comparison: generate double mean_census = .
frame wb_comparison: generate double std_diff = .
frame wb_comparison: generate double pct_diff = .
frame wb_comparison: generate double z = .
frame wb_comparison: generate double missing_survey = .
frame wb_comparison: generate double missing_census = .
frame wb_comparison: generate double ks = .
frame wb_comparison: generate double share_diff = .
frame wb_comparison: generate double outside = .
frame wb_comparison: generate double n_cat = .
frame wb_comparison: generate double z_share = .
frame wb_comparison: generate double p1_survey = .
frame wb_comparison: generate double p50_survey = .
frame wb_comparison: generate double p99_survey = .
frame wb_comparison: generate double p1_census = .
frame wb_comparison: generate double p50_census = .
frame wb_comparison: generate double p99_census = .
frame wb_comparison: generate str80 flags = ""

mata:
real scalar wb_mean(real colvector x, real colvector w)
{
    real colvector ok, xx, ww
    ok = (x :< .) :& (w :< .)
    if (!sum(ok)) return(.)
    xx = select(x, ok); ww = select(w, ok)
    return(sum(xx :* ww) / sum(ww))
}
real scalar wb_se(real colvector x, real colvector w, real colvector g)
{
    real colvector ok, totals, xx, ww, gg
    real matrix a, panels
    real scalar mu, k, i
    ok = (x :< .) :& (w :< .)
    xx = select(x, ok); ww = select(w, ok); gg = select(g, ok)
    if (rows(xx) < 2) return(.)
    mu = sum(ww :* xx) / sum(ww)
    a = select((gg, ww :* (xx :- mu)), gg :< .)
    if (!rows(a)) return(.)
    a = sort(a, 1); panels = panelsetup(a, 1); k = rows(panels)
    if (k < 2) return(.)
    totals = J(k, 1, 0)
    for (i = 1; i <= k; i++) totals[i] = sum(a[|panels[i,1],2 \ panels[i,2],2|])
    return(sqrt(k/(k-1)*sum(totals:^2))/sum(ww))
}
real rowvector wb_quantiles(real colvector x, real colvector w)
{
    real colvector ok, c
    real matrix a
    real rowvector qs, out
    real scalar i, j
    ok = (x :< .) :& (w :< .)
    a = sort(select((x,w), ok), (1,2))
    if (!rows(a)) return(J(1,3,.))
    c = runningsum(a[,2]) / sum(a[,2])
    qs = (.01,.5,.99); out = J(1,3,.)
    for (i = 1; i <= 3; i++) {
        if (qs[i] <= c[1]) out[i] = a[1,1]
        else if (qs[i] >= c[rows(c)]) out[i] = a[rows(a),1]
        else {
            j = selectindex(c :>= qs[i])[1]
            out[i] = a[j-1,1] + (a[j,1]-a[j-1,1])*(qs[i]-c[j-1])/(c[j]-c[j-1])
        }
    }
    return(out)
}
real scalar wb_ks(real colvector xs, real colvector ws, real colvector xc, real colvector wc)
{
    real matrix a, b, panels
    real scalar i, cs, cc, out, sws, swc
    a = select((xs,ws), (xs :< .) :& (ws :< .))
    b = select((xc,wc), (xc :< .) :& (wc :< .))
    if (!rows(a) | !rows(b)) return(.)
    sws = sum(a[,2]); swc = sum(b[,2])
    a = sort((a[,1], a[,2]/sws, J(rows(a),1,0)) \
             (b[,1], J(rows(b),1,0), b[,2]/swc), 1)
    panels = panelsetup(a,1); cs = cc = out = 0
    for (i = 1; i <= rows(panels); i++) {
        cs = cs + sum(a[|panels[i,1],2 \ panels[i,2],2|])
        cc = cc + sum(a[|panels[i,1],3 \ panels[i,2],3|])
        out = max((out,abs(cs-cc)))
    }
    return(out)
}
void wb_one(string scalar var, string scalar kind, real colvector xs, real colvector ws,
            real colvector xc, real colvector wc, real colvector clusters,
            string scalar domain, real scalar national)
{
    real colvector ok, cats, valid_s, valid_c, ind
    real rowvector result, q
    real scalar ms, mc, sd, n_eff, se, deff, z, sdiff, i, d, maxd, at, sec, outside
    real scalar nc, zs, n, denom, val, share_s, share_c, newshare
    string scalar flags, frame
    result = J(1,20,.)
    ms = wb_mean(xs,ws); mc = wb_mean(xc,wc)
    ok = (xs :< .) :& (ws :< .)
    n = sum(ok); sd = n > 1 ? sqrt(sum(select(ws,ok) :* (select(xs,ok) :- ms):^2)/sum(select(ws,ok))) : .
    n_eff = n ? sum(select(ws,ok))^2/sum(select(ws,ok):^2) : 0
    se = wb_se(xs,ws,clusters)
    deff = (sd < . & sd > 0 & se < . & n_eff > 1) ? (se/(sd/sqrt(n_eff)))^2 : 1
    result[1] = rows(xs)
    result[2] = n_eff/max((deff,1))
    result[3] = ms; result[4] = mc
    result[5] = (sd < . & sd > 0) ? abs(ms-mc)/sd : .
    result[6] = (mc < . & mc != 0) ? 100*abs(mc-ms)/abs(mc) : .
    z = (se < . & se > 0) ? abs(ms-mc)/se : .
    result[7] = z
    result[8] = mean(xs :>= .); result[9] = mean(xc :>= .)
    flags = ""
    if (result[5] < . & result[5] > .2 & z < . & z > 2.58) flags = "mean"
    if (kind == "continuous") {
        result[10] = wb_ks(xs,ws,xc,wc)
        q = wb_quantiles(xs,ws); result[15..17] = q
        q = wb_quantiles(xc,wc); result[18..20] = q
        valid_s = select(xs, xs :< .); valid_c = selectindex(xc :< .)
        if (national & rows(valid_s) & rows(valid_c) & !any(wc[valid_c] :>= .)) {
            denom = sum(wc[valid_c])
            outside = sum(wc[valid_c] :* ((xc[valid_c] :< min(valid_s)) :| (xc[valid_c] :> max(valid_s)))) / denom
            result[12] = outside
        }
        if (result[10] < . & result[10] > max((.10,1.63/sqrt(max((result[2],1))))))
            flags = flags + (flags == "" ? "" : "; ") + "distribution"
    }
    else {
        ok = (xs :< .) :& (ws :< .); valid_s = selectindex(ok)
        ok = (xc :< .) :& (wc :< .); valid_c = selectindex(ok)
        cats = uniqrows(sort(xs[valid_s] \ xc[valid_c],1))
        nc = rows(cats); result[13] = nc; maxd = -1; at = .
        newshare = 0
        for (i = 1; i <= nc; i++) {
            val = cats[i]
            share_s = rows(valid_s) ? sum(ws[valid_s] :* (xs[valid_s] :== val))/sum(ws[valid_s]) : 0
            share_c = rows(valid_c) ? sum(wc[valid_c] :* (xc[valid_c] :== val))/sum(wc[valid_c]) : 0
            d = abs(share_s-share_c)
            if (d > maxd) {
                maxd = d
                at = val
            }
            if (!sum(xs[valid_s] :== val)) newshare = newshare + share_c
        }
        if (nc) {
            result[11] = maxd
            ind = (xs :== at); ind[selectindex(xs :>= .)] = J(sum(xs :>= .),1,.)
            sec = wb_se(ind,ws,clusters)
            zs = (sec < . & sec > 0) ? maxd/sec : .
            result[14] = zs
            if (maxd > .05 & zs < . & zs > invnormal(1-.005/max((nc-1,1))))
                flags = flags + (flags == "" ? "" : "; ") + "shares"
        }
        if (national) result[12] = newshare
    }
    if (result[12] < . & result[12] > .01)
        flags = flags + (flags == "" ? "" : "; ") + "outside survey range"
    frame = st_framecurrent(); st_framecurrent("wb_comparison")
    n = st_nobs()+1; st_addobs(1)
    st_sstore(n,"variable",var); st_sstore(n,"domain",domain)
    st_sstore(n,"kind",kind); st_sstore(n,"flags",flags)
    st_store(n,("n_survey","n_eff","mean_survey","mean_census","std_diff","pct_diff","z",
                "missing_survey","missing_census","ks","share_diff","outside","n_cat","z_share",
                "p1_survey","p50_survey","p99_survey","p1_census","p50_census","p99_census"),result)
    st_framecurrent(frame)
}
void wb_compare_variable(string scalar var, string scalar area, string scalar sw,
                         string scalar cw, string scalar cluster, real scalar level)
{
    real colvector xs, xc, ws, wc, gs, gc, as, ac, u, si, ci
    real matrix ps, pc, os, oc
    real scalar k, i, j, ds, dc
    string scalar kind, frame
    frame = st_framecurrent()
    xs = st_data(.,var); as = st_data(.,area)
    ws = sw == "" ? J(rows(xs),1,1) : st_data(.,sw)
    gs = st_data(.,cluster)
    st_framecurrent("wb_census")
    xc = st_data(.,var); ac = st_data(.,area)
    wc = cw == "" ? J(rows(xc),1,1) : st_data(.,cw)
    st_framecurrent(frame)
    if (any(select(ws,ws:<.) :<= 0) | any(select(wc,wc:<.) :<= 0)) {
        errprintf("Comparison requires positive survey and census weights.\n")
        exit(459)
    }
    u = uniqrows(sort(select(xs,xs:<.) \ select(xc,xc:<.),1)); k = rows(u)
    if (!k) kind = "empty"
    else if (k == 2 & all((u :== 0) :| (u :== 1))) kind = "binary"
    else if (k <= 15 & all(abs(u :- round(u)) :<= 1e-8 :+ 1e-5:*abs(round(u)))) kind = "categorical"
    else kind = "continuous"
    wb_one(var,kind,xs,ws,xc,wc,gs,"All",1)
    if (level >= .) return
    as = floor(as:/10^level); ac = floor(ac:/10^level)
    os = sort(select((as,(1::rows(as))),as:<.),1)
    oc = sort(select((ac,(1::rows(ac))),ac:<.),1)
    if (!rows(os) | !rows(oc)) return
    ps = panelsetup(os,1); pc = panelsetup(oc,1); i = j = 1
    while (i <= rows(ps) & j <= rows(pc)) {
        ds = os[ps[i,1],1]; dc = oc[pc[j,1],1]
        if (ds < dc) {
            i++
            continue
        }
        if (dc < ds) {
            j++
            continue
        }
        si = os[|ps[i,1],2 \ ps[i,2],2|]
        ci = oc[|pc[j,1],2 \ pc[j,2],2|]
        if (rows(si) >= 2 & rows(ci) >= 2)
            wb_one(var,kind,xs[si],ws[si],xc[ci],wc[ci],gs[si],strtrim(strofreal(ds,"%21.0f")),0)
        i++; j++
    }
}
end
