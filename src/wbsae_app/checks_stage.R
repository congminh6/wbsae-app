# The R and Python random-number generators differ, so simulated checks need not match exactly.
check_normality <- function(x, seed = 20261205) {
  x <- x[is.finite(x)]; n <- length(x)
  skew <- kurt <- w <- p <- jb <- jbp <- NA_real_
  if (n >= 3 && sd(x) > 0) {
    z <- (x - mean(x)) / sqrt(mean((x - mean(x))^2))
    skew <- mean(z^3); kurt <- mean(z^4) - 3
  }
  if (n >= 8 && is.finite(skew)) {
    if (n > 5000) { set.seed(seed); s <- sample(x, 5000) } else s <- x
    test <- shapiro.test(s); w <- unname(test$statistic); p <- test$p.value
    jb <- n * (skew^2 / 6 + kurt^2 / 24); jbp <- exp(-jb / 2)
  }
  data.frame(n = n, skew = skew, kurt = kurt, shapiro_w = w, shapiro_p = p,
             jarque_bera = jb, jb_p = jbp, subsample = n > 5000)
}
check_bins <- function(x, w) {
  if (any(!is.finite(x) | !is.finite(w) | w <= 0))
    stop("Prediction checks require finite values and positive weights")
  ord <- order(x, seq_along(x)); out <- integer(length(x))
  out[ord] <- pmin(as.integer(cumsum(w[ord]) / sum(w) * 100 - 1e-9) + 1L, 100L)
  out
}
check_xb <- function(fit, cen, census_weight) {
  names <- names(fit$b_gls); vars <- setdiff(names, "_cons")
  if (!all(vars %in% names(cen))) stop("A fitted covariate is missing from the census")
  ok <- rowSums(!is.finite(as.matrix(cen[, vars, drop = FALSE]))) == 0
  xc <- as.matrix(cen[ok, vars, drop = FALSE])
  xb_c <- as.vector(xc %*% fit$b_gls[vars] + fit$b_gls[["_cons"]])
  wc <- if (is.null(census_weight)) rep(1, length(xb_c)) else cen[[census_weight]][ok]
  xb_s <- as.vector(fit$prep$X %*% fit$b_gls)
  ws <- if (is.null(fit$prep$w)) rep(1, length(xb_s)) else fit$prep$w
  gs <- check_bins(xb_s, ws); gc <- check_bins(xb_c, wc)
  pop_sd <- function(x) if (length(x) > 1) sqrt(mean((x - mean(x))^2)) else NA_real_
  tab <- do.call(rbind, lapply(1:100, function(q) {
    a <- xb_s[gs == q]; b <- xb_c[gc == q]
    data.frame(quantile = q, survey_mean = if (length(a)) mean(a) else NA_real_,
               survey_sd = pop_sd(a), census_mean = if (length(b)) mean(b) else NA_real_,
               census_sd = pop_sd(b))
  }))
  tab$gap <- tab$census_mean - tab$survey_mean
  weighted_var <- sum(ws * (xb_s - weighted.mean(xb_s, ws))^2) /
                  (sum(ws) - sum(ws^2) / sum(ws))
  tab$gap_in_sd <- tab$gap / sqrt(weighted_var)
  list(table = tab, mean_survey = weighted.mean(xb_s, ws), mean_census = weighted.mean(xb_c, wc))
}
check_twentile <- function(fit, varest, folds = 10, reps = 50, seed = 20261205) {
  y <- fit$prep$y; X <- fit$prep$X; area <- fit$prep$area
  w <- if (is.null(fit$prep$w)) rep(1, length(y)) else fit$prep$w
  if (any(!is.finite(w) | w <= 0)) stop("Twentile checks require finite, positive survey weights")
  order_y <- order(y, w); qs <- seq(.05, .95, .05)
  lines <- approx(cumsum(w[order_y]) / sum(w), y[order_y], xout = qs,
                  rule = 2, ties = "ordered")$y
  actual <- vapply(lines, function(z) sum(w * (y < z)) / sum(w), numeric(1))
  simulate <- function(mu, area, sd_area, sigma_eps2, w, means = NULL) {
    ua <- sort(unique(area)); idx <- match(area, ua)
    if (is.null(means)) means <- rep(0, length(ua))
    out <- rep(0, length(lines))
    for (i in seq_len(reps)) {
      eta <- means + sd_area * rnorm(length(ua))
      draw <- mu + eta[idx] + sqrt(sigma_eps2) * rnorm(length(mu))
      out <- out + vapply(lines, function(z) sum(w * (draw < z)) / sum(w), numeric(1))
    }
    out / reps
  }
  ua <- sort(unique(area)); loc <- fit$fit$loc; idx <- match(ua, loc[, 1])
  eta <- loc[idx, 2]; eta[is.na(eta)] <- 0
  eta_var <- loc[idx, 3]; eta_var[is.na(eta_var)] <- fit$fit$sigma_eta2
  set.seed(seed)
  ins <- simulate(as.vector(X %*% fit$b_gls), area, sqrt(pmax(eta_var, 0)),
                  fit$fit$sigma_eps2, w, eta)
  out <- data.frame(percentile = seq(5, 95, 5), line_model_scale = lines,
                    survey_pct = 100 * actual, in_sample_pct = 100 * ins)
  cols <- sprintf("x%04d", seq_len(ncol(X) - 1) - 1L)
  d <- as.data.frame(X[, seq_along(cols), drop = FALSE]); names(d) <- cols
  d$y <- y; d$area <- area; d$w <- w
  folds <- max(2, min(folds, length(ua)))
  set.seed(seed)
  fold_of <- setNames((seq_along(ua) - 1L) %% folds, sample(ua, length(ua)))
  fold <- unname(fold_of[as.character(area)])
  cnt <- rep(0, length(lines)); wsum <- 0; used <- failed <- 0L
  for (k in seq_len(folds) - 1L) {
    tr <- fold != k; te <- fold == k
    if (!any(tr) || !any(te)) next
    model <- tryCatch(wbsae::fit_lmm(d[tr, , drop = FALSE], "y", cols, "area",
                                     weights = "w", varest = varest),
                      error = function(e) { warning(paste("Fold", k, "failed:", conditionMessage(e))); NULL })
    if (is.null(model)) { failed <- failed + 1L; next }
    mu <- as.vector(X[te, , drop = FALSE] %*% model$b_gls)
    cnt <- cnt + simulate(mu, area[te], sqrt(max(model$fit$sigma_eta2, 0)),
                          model$fit$sigma_eps2, w[te]) * sum(w[te])
    wsum <- wsum + sum(w[te]); used <- used + 1L
  }
  if (used) out$out_of_sample_pct <- 100 * cnt / wsum
  for (type in c("in_sample", "out_of_sample")) {
    key <- paste0(type, "_pct")
    if (key %in% names(out)) {
      out[[paste0(type, "_diff_pp")]] <- out[[key]] - out$survey_pct
      out[[paste0(type, "_diff_rel_pct")]] <- 100 * out[[paste0(type, "_diff_pp")]] / out$survey_pct
    }
  }
  attr(out, "folds_used") <- used; attr(out, "folds_failed") <- failed
  out
}
normality <- rbind(
  `Welfare (model scale)` = check_normality(fit$prep$y),
  `Household residuals` = check_normality(fit$fit$eps),
  `Area effects` = check_normality(fit$fit$loc[, 2]))
xb <- check_xb(fit, cen, census_weight)
twentile <- check_twentile(fit, varest)
print(normality); print(xb$table); print(twentile)
cat("Out-of-sample folds used:", attr(twentile, "folds_used"),
    "; failed:", attr(twentile, "folds_failed"), "\n")
pdf("model_checks.pdf")
items <- list(`Welfare on the model scale` = fit$prep$y,
              `Household residuals` = fit$fit$eps, `Area effects` = fit$fit$loc[, 2])
for (label in names(items)) {
  item <- items[[label]]
  item <- item[is.finite(item)]
  if (length(item) < 3 || sd(item) == 0) {
    plot.new(); title(main = paste(label, "- insufficient variation"))
    next
  }
  hist(item, probability = TRUE, main = label, xlab = "")
  lines(density(item))
  curve(dnorm(x, mean(item), sd(item)), add = TRUE, col = 2, lty = 2)
  qqnorm(item, main = paste(label, "- Q-Q")); qqline(item)
  sorted <- sort(item)
  theoretical <- pnorm((sorted - mean(item)) / sqrt(mean((item - mean(item))^2)))
  plot(theoretical, (seq_along(sorted) - .5) / length(sorted), type = "l",
       xlab = "Normal probability", ylab = "Empirical probability", main = paste(label, "- P-P"))
  abline(0, 1, col = 2, lty = 2)
}
matplot(xb$table$quantile, xb$table[, c("survey_mean", "census_mean")], type = "l",
        xlab = "Quantile", ylab = "Mean prediction", main = "Survey and census predictions")
legend("topleft", c("Survey", "Census"), col = 1:2, lty = 1:2)
matplot(twentile$percentile, twentile[, grep("_diff_pp$", names(twentile)), drop = FALSE],
        type = "l", xlab = "Percentile", ylab = "Difference in percentage points")
dev.off()
