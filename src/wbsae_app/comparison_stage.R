# The survey/census comparison uses row weights and clustered survey standard errors.
compare_kind <- function(x) {
  u <- unique(x[is.finite(x)])
  if (!length(u)) return("empty")
  if (length(u) == 2 && all(u %in% c(0, 1))) return("binary")
  if (length(u) <= 15 && all(abs(u - round(u)) <= 1e-8 + 1e-5 * abs(round(u))))
    return("categorical")
  "continuous"
}
compare_mean <- function(x, w) {
  ok <- is.finite(x) & is.finite(w)
  if (!any(ok)) return(NA_real_)
  sum(x[ok] * w[ok]) / sum(w[ok])
}
compare_se <- function(x, w, cluster) {
  ok <- is.finite(x) & is.finite(w)
  x <- x[ok]; w <- w[ok]; cluster <- cluster[ok]
  if (length(x) < 2) return(NA_real_)
  mu <- sum(w * x) / sum(w)
  totals <- tapply(w * (x - mu), cluster, sum)
  k <- length(totals)
  if (k < 2) return(NA_real_)
  sqrt(k / (k - 1) * sum(totals^2)) / sum(w)
}
compare_quantiles <- function(x, w) {
  ok <- is.finite(x) & is.finite(w)
  x <- x[ok]; w <- w[ok]
  if (!length(x)) return(rep(NA_real_, 3))
  ord <- order(x, w); x <- x[ord]; w <- w[ord]
  if (length(x) == 1) return(rep(x, 3))
  approx(cumsum(w) / sum(w), x, xout = c(.01, .5, .99), rule = 2,
         ties = "ordered")$y
}
compare_shares <- function(x, w) {
  ok <- is.finite(x) & is.finite(w)
  totals <- tapply(w[ok], x[ok], sum)
  totals / sum(totals)
}
compare_one <- function(xs, ws, xc, wc, cluster, kind, national) {
  ms <- compare_mean(xs, ws); mc <- compare_mean(xc, wc)
  ok <- is.finite(xs) & is.finite(ws)
  sd <- if (sum(ok) > 1) sqrt(sum(ws[ok] * (xs[ok] - ms)^2) / sum(ws[ok])) else NA_real_
  n_eff <- if (any(ok)) sum(ws[ok])^2 / sum(ws[ok]^2) else 0
  se <- compare_se(xs, ws, cluster)
  deff <- if (is.finite(sd) && sd > 0 && is.finite(se) && n_eff > 1)
    (se / (sd / sqrt(n_eff)))^2 else 1
  out <- list(kind = kind, n_eff = n_eff / max(deff, 1), mean_survey = ms, mean_census = mc,
              std_diff = if (is.finite(sd) && sd > 0) abs(ms - mc) / sd else NA_real_,
              pct_diff = if (is.finite(mc) && mc != 0) 100 * abs(mc - ms) / abs(mc) else NA_real_,
              z = if (is.finite(se) && se > 0) abs(ms - mc) / se else NA_real_,
              missing_survey = mean(!is.finite(xs)), missing_census = mean(!is.finite(xc)),
              ks = NA_real_, share_diff = NA_real_, outside = NA_real_,
              n_cat = NA_integer_, z_share = NA_real_,
              p1_survey = NA_real_, p50_survey = NA_real_, p99_survey = NA_real_,
              p1_census = NA_real_, p50_census = NA_real_, p99_census = NA_real_)
  if (kind == "continuous") {
    qs <- compare_quantiles(xs, ws); qc <- compare_quantiles(xc, wc)
    out[c("p1_survey", "p50_survey", "p99_survey")] <- as.list(qs)
    out[c("p1_census", "p50_census", "p99_census")] <- as.list(qc)
    a <- is.finite(xs) & is.finite(ws); b <- is.finite(xc) & is.finite(wc)
    if (any(a) && any(b)) {
      grid <- sort(unique(c(xs[a], xc[b])))
      ecdf_weighted <- function(x, w) {
        ord <- order(x); x <- x[ord]; w <- w[ord]
        c(0, cumsum(w) / sum(w))[findInterval(grid, x) + 1]
      }
      out$ks <- max(abs(ecdf_weighted(xs[a], ws[a]) - ecdf_weighted(xc[b], wc[b])))
    }
    if (national && any(is.finite(xc))) {
      okc <- is.finite(xc)
      lo <- min(xs, na.rm = TRUE); hi <- max(xs, na.rm = TRUE)
      out$outside <- sum(wc[okc] * (xc[okc] < lo | xc[okc] > hi)) / sum(wc[okc])
    }
  } else {
    s1 <- compare_shares(xs, ws); s2 <- compare_shares(xc, wc)
    cats <- sort(unique(c(as.numeric(names(s1)), as.numeric(names(s2)))))
    if (length(cats)) {
      v1 <- s1[match(as.character(cats), names(s1))]
      v2 <- s2[match(as.character(cats), names(s2))]
      v1[is.na(v1)] <- 0; v2[is.na(v2)] <- 0
      d <- abs(v1 - v2); at <- which.max(d)
      sec <- compare_se(ifelse(is.finite(xs), as.numeric(xs == cats[at]), NA_real_), ws, cluster)
      out$share_diff <- d[at]; out$n_cat <- length(cats)
      out$z_share <- if (is.finite(sec) && sec > 0) d[at] / sec else Inf
    } else out$n_cat <- 0L
    if (national) {
      new <- setdiff(names(s2), names(s1))
      out$outside <- if (length(new)) sum(s2[new]) else 0
    }
  }
  flags <- character()
  if (is.finite(out$std_diff) && out$std_diff > .2 && is.finite(out$z) && out$z > 2.58)
    flags <- c(flags, "mean")
  if (kind == "continuous" && is.finite(out$ks) &&
      out$ks > max(.10, 1.63 / sqrt(max(out$n_eff, 1))))
    flags <- c(flags, "distribution")
  if (kind != "continuous" && is.finite(out$share_diff) && out$share_diff > .05 &&
      is.finite(out$z_share) && out$z_share > qnorm(1 - .005 / max(out$n_cat - 1, 1)))
    flags <- c(flags, "shares")
  if (is.finite(out$outside) && out$outside > .01) flags <- c(flags, "outside survey range")
  out$flags <- paste(flags, collapse = "; ")
  out
}
compare_data <- function(svy, cen, candidates, survey_weight, census_weight, cluster, area, level = NULL) {
  ws <- if (is.null(survey_weight)) rep(1, nrow(svy)) else svy[[survey_weight]]
  wc <- if (is.null(census_weight)) rep(1, nrow(cen)) else cen[[census_weight]]
  groups <- if (is.null(level)) "All" else {
    ds <- floor(svy[[area]] / 10^level); dc <- floor(cen[[area]] / 10^level)
    sort(intersect(unique(ds[is.finite(ds)]), unique(dc[is.finite(dc)])))
  }
  rows <- list()
  for (v in candidates) {
    if (!(v %in% names(svy) && v %in% names(cen))) next
    k <- compare_kind(c(svy[[v]], cen[[v]]))
    for (g in groups) {
      si <- if (is.null(level)) rep(TRUE, nrow(svy)) else !is.na(ds) & ds == g
      ci <- if (is.null(level)) rep(TRUE, nrow(cen)) else !is.na(dc) & dc == g
      if (!is.null(level) && (sum(si) < 2 || sum(ci) < 2)) next
      result <- compare_one(svy[[v]][si], ws[si], cen[[v]][ci], wc[ci],
                            svy[[cluster]][si], k, is.null(level))
      row <- lapply(c(list(variable = v, domain = g),
                      if (!is.null(level)) list(n_survey = sum(si)), result), unname)
      rows[[length(rows) + 1]] <- as.data.frame(row, stringsAsFactors = FALSE)
    }
  }
  if (length(rows)) do.call(rbind, rows) else data.frame()
}
