# Markov Model Skeleton (heemod-style or base R)
# Teaching template — expand with your own data

library(heemod)  # or use base R matrix approach below

# ----- Parameters -----
cycles <- 10
discount_rate <- 0.035

# Transition probabilities (example 3-state: Healthy, Sick, Dead)
# Rows sum to 1
trans_healthy <- c(Healthy = 0.85, Sick = 0.10, Dead = 0.05)
trans_sick    <- c(Healthy = 0.05, Sick = 0.70, Dead = 0.25)
trans_dead    <- c(Healthy = 0.00, Sick = 0.00, Dead = 1.00)

# Utilities
util <- c(Healthy = 0.90, Sick = 0.60, Dead = 0.00)

# Costs (annual)
cost <- c(Healthy = 200, Sick = 1500, Dead = 0)

# ----- Base R cohort simulation -----
state <- c(Healthy = 1, Sick = 0, Dead = 0)
trans_matrix <- rbind(trans_healthy, trans_sick, trans_dead)

results <- data.frame(cycle = 0:cycles, qaly = NA, cost = NA)
for (t in 0:cycles) {
  results$qaly[t+1] <- sum(state * util)
  results$cost[t+1] <- sum(state * cost)
  state <- state %*% trans_matrix
}

# Discount
results$qaly_disc <- results$qaly / (1 + discount_rate)^results$cycle
results$cost_disc <- results$cost / (1 + discount_rate)^results$cycle

total_qaly <- sum(results$qaly_disc)
total_cost <- sum(results$cost_disc)
cat("Total discounted QALYs:", round(total_qaly, 3), "\n")
cat("Total discounted cost:", round(total_cost, 0), "\n")

# ----- Next steps -----
# 1. Replace example transitions with values extracted from a trial
# 2. Add a second strategy and calculate ICER
# 3. Implement PSA with rbeta / rgamma
# 4. Or convert to heemod for cleaner syntax
