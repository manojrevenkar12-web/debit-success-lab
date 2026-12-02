# Roadmap: next two quarters

Written from the held-out results in the README. Each bet names the result it comes from.

## Q1

1. **Recalibrate the failure model monthly and alert on the calibration gap, not only PSI.** After the cost-of-living
   squeeze the model still ranks payers well and its scores barely drift, but it under-predicts failures by about a
   quarter. Owner: Payment success DS lead.
2. **Grow open-banking consent where retries fail most.** Without open-banking features the retry model makes more
   attempts and recovers less. Work with Product on where consent is asked.
3. **Keep a 5% exploration budget in retry timing.** A model trained only on fixed-day retries recovers less; the team
   needs retries on other days to keep learning.

## Q2

4. **Roll out the fraud step-up.** Cost-tuned thresholds with an account check beat blocking at 0.5 and lose far fewer
   good payers than the rules. Start with merchants in the categories with the highest claim rates.
5. **Decide on smart charge dates with merchants, not on money.** Moving charge dates cuts first-attempt failures by
   about a quarter but adds no money once retries are model-driven. Offer it where merchants value fewer failure notices.
6. **Measure cancellations after failed attempts directly.** Much of the retry model's value comes from avoided
   cancellations; replace the simulation's assumption with a measured rate before the next planning cycle.
