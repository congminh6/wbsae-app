# The selection procedures use the same complete survey sample and VIF screening as the Studio.
select_model <- function(svy, candidates, area, weight, method, pr, vif_limit, metric, varest) {
  candidates <- unique(candidates[candidates %in% names(svy) & candidates != "_wbsae_y"])
  if (!length(candidates)) stop("There are no candidate covariates")
  needed <- unique(c("_wbsae_y", area, candidates, weight))
  complete <- svy[complete.cases(svy[, needed, drop = FALSE]), , drop = FALSE]
  weights <- if (is.null(weight)) rep(1, nrow(complete)) else complete[[weight]]
  if (any(!is.finite(weights) | weights <= 0))
    stop("R selection requires finite, positive survey weights")
  post_vif <- wbsae::stepvif(complete, candidates, weights, vif_limit)
  log <- character()
  dropped <- setdiff(candidates, post_vif)
  if (length(dropped)) log <- c(log, paste("VIF >", vif_limit, ": dropped", paste(dropped, collapse = ", ")))
  fit <- function(vars) {
    x <- cbind(`(Intercept)` = 1, as.matrix(complete[, vars, drop = FALSE]))
    model <- stats::lm.wfit(x, complete[["_wbsae_y"]], weights)
    if (model$rank < ncol(x)) stop("Selection model has collinear covariates")
    model
  }
  pvalues <- function(f, vars) {
    variance <- sum(weights * f$residuals^2) / f$df.residual
    cov <- chol2inv(f$qr$qr[seq_len(f$rank), seq_len(f$rank), drop = FALSE]) * variance
    p <- 2 * pt(abs(f$coefficients / sqrt(diag(cov))), df = f$df.residual, lower.tail = FALSE)
    stats::setNames(p[-1], vars)
  }
  scores_for <- function(vars) {
    f <- fit(vars)
    n <- nrow(complete); k <- length(vars) + 1
    rss <- sum(weights * f$residuals^2)
    ll <- -.5 * n * (log(2 * pi) + log(rss / n) + 1) + .5 * sum(log(weights))
    aic <- -2 * ll + 2 * f$rank
    bic <- -2 * ll + log(n) * f$rank
    y <- complete[["_wbsae_y"]]
    r2 <- 1 - rss / sum(weights * (y - weighted.mean(y, weights))^2)
    c(aic = aic, aicc = aic + 2 * k * (k + 1) / max(n - k - 1, 1),
      bic = bic, adj_r2 = 1 - (1 - r2) * (n - 1) / max(n - k, 1))
  }
  alpha <- list(zvarlist = character(), yhatlist = character(), yhat2list = character())
  scores <- list(); capped <- FALSE
  if (method == "sae_auto" || method == "stepwise_backward") {
    selected <- post_vif
    limit <- if (method == "sae_auto") .20 else pr / 100
    while (length(selected)) {
      p <- pvalues(fit(selected), selected)
      bad <- which(!is.na(p) & p > limit)
      if (!length(bad)) break
      remove <- selected[bad[which.max(p[bad])]]
      log <- c(log, paste("Backward p-value: removed", remove))
      selected <- selected[selected != remove]
    }
    if (method == "sae_auto") {
      if (!length(selected)) stop("No variables remain after backward p-value selection")
      auto <- wbsae::sae_model_auto(complete, "_wbsae_y", selected, area, weights = weight,
                                    varest = varest, pr = pr, stepvif_threshold = vif_limit,
                                    method = "stepwise", verbose = FALSE)
      alpha <- auto[c("zvarlist", "yhatlist", "yhat2list")]
      while (length(selected)) {
        model <- wbsae::fit_lmm(complete, "_wbsae_y", selected, area, weights = weight,
                                varest = varest, zvar = alpha$zvarlist,
                                yhat = alpha$yhatlist, yhat2 = alpha$yhat2list)
        tab <- wbsae::coef_table(model, "gls")
        tab <- tab[rownames(tab) != "_cons", , drop = FALSE]
        bad <- which(!is.na(tab$p_value) & tab$p_value > pr / 100)
        if (!length(bad)) break
        remove <- rownames(tab)[bad[which.max(tab$p_value[bad])]]
        selected <- selected[selected != remove]
        log <- c(log, paste("Final GLS: removed", remove))
      }
    }
  } else if (method == "stepwise_forward") {
    selected <- character(); remaining <- post_vif
    while (length(remaining)) {
      p <- vapply(remaining, function(v) pvalues(fit(c(selected, v)), c(selected, v))[[v]], numeric(1))
      ord <- order(p, remaining, na.last = NA)
      if (!length(ord) || p[ord[1]] >= pr / 100) break
      add <- remaining[ord[1]]
      selected <- c(selected, add); remaining <- remaining[remaining != add]
      log <- c(log, paste("Forward p-value: added", add))
    }
  } else if (method %in% c("aic_backward", "aic_forward", "vselect_backward", "vselect_forward")) {
    backward <- grepl("backward", method)
    selected <- if (backward) post_vif else character()
    remaining <- if (backward) character() else post_vif
    while (if (backward) length(selected) > 1 else length(remaining) > 0) {
      options <- if (backward) selected else remaining
      values <- vapply(options, function(v) scores_for(if (backward) selected[selected != v]
                                                       else c(selected, v))[["aic"]], numeric(1))
      choice <- order(values, options)[1]
      if (length(selected) && values[choice] >= scores_for(selected)[["aic"]]) break
      v <- options[choice]
      if (backward) selected <- selected[selected != v] else {
        selected <- c(selected, v); remaining <- remaining[remaining != v]
      }
      log <- c(log, paste(if (backward) "Backward AIC: removed" else "Forward AIC: added", v))
    }
  } else if (method == "vselect_best") {
    capped <- length(post_vif) > 25
    vars <- head(post_vif, 25)
    if (!(metric %in% c("aic", "aicc", "bic", "adj_r2"))) metric <- "aic"
    best_rank <- Inf; selected <- character()
    for (size in seq_along(vars)) {
      indexes <- seq_len(size)
      best_size <- Inf
      repeat {
        set <- vars[indexes]
        s <- scores_for(set)
        rank <- if (metric == "adj_r2") -s[[metric]] else s[[metric]]
        if (rank < best_size) {
          best_size <- rank
          best <- list(size = size, variables = set, scores = s)
        }
        i <- size
        while (i > 0 && indexes[i] == length(vars) - size + i) i <- i - 1
        if (i == 0) break
        indexes[i] <- indexes[i] + 1
        if (i < size) indexes[(i + 1):size] <- indexes[i] + seq_len(size - i)
      }
      scores[[size]] <- best
      if (best_size < best_rank) {
        best_rank <- best_size; selected <- best$variables
      }
    }
  } else stop(paste("Unknown selection method:", method))
  c(list(xvarlist = selected), alpha, list(log = log, capped = capped, scores = scores))
}
