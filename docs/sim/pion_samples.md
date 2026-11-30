# Pion samples

The test-beam pion runs, with simulated templates to fit their content, and the pion background at E2. Setup:
[running_campaigns.md](running_campaigns.md). Produced (TB2026-06/Simulation/Processed/): `pion_templates_v1` and
`pion_E2_v1`; the data runs are in Reconstruction/.

## 1. The pion runs (10, 20, 30 GeV, th210): data and templates

`simulation/campaign/runs_pion.txt`: runs 161, 162 (10 GeV), 164 (20), 165 (30).

**They are mostly e±.** Two thirds or more of their events are EM showers (start at once, compact, full energy), which
a simulated pion makes in less than 1 % of the cases; the MIP-like events are a wide, off-centre halo that behaves like
muons. So the runs are not simulated as pion runs: e+, pi+ and the muon halo are simulated separately, as templates,
and the mixture is fitted to the data.

Data reconstruction (event building + PID, then the valtrees), through `simulation/campaign/launch_pions.sh` (modes,
options and environment in its header; without `--submit` it only writes the DAGs, and `reco` creates the empty run
folders):

    bash simulation/campaign/launch_pions.sh reco --submit
    bash simulation/campaign/launch_pions.sh valtree           # when it has finished

From another account: `DATA_RECO=<your EOS folder>` in both commands. `reco` marks the CONVERT nodes of
`generate_reco_dag.py` DONE: each of these runs is decoded in one `chunk_0000.root`, but the generator lists every raw
`.bin_NNNN` file and CONVERT would write chunk_0001... into the shared `rundata_converted_gaudi/`. Do not call the
generator directly on these runs.

Templates, `simulation/campaign/pion_run_templates.txt` (e+ and pi+ per energy, and mu+ for the halo of the 10 GeV runs,
50k events each). The e+ and pi+ guns share the beam of each run, measured on the entry point (layers 0-2) of its
EM-like events; they are not tuned run by run (the spot tuning of `make_run_sim_dag.py` cuts on showers):

    python3 simulation/campaign/make_sim_dag.py --campaign pion_templates_v1 --points simulation/campaign/pion_run_templates.txt \
        --nevents 50000 --seed-offset 110000000 --dag-dir $PWD/<new folder>   # check the printout; then with --submit

Output: `pid/<name>_{digi,nodigi}/*.valtree.root`. Compare data and templates with the same cuts, on all the events
(not only the shower-like ones).

`launch_pions.sh runs` (the same runs simulated with pi+ only, gun tuned on the shower-like events) is the first plan and
is not used: the shower cut selects the electrons of these runs.

## 2. Background at E2 (10, 20, 30, 40, 50 GeV, th230)

`simulation/campaign/pion_points.txt`, one file per energy, 50k events each; independent of step 1, to be redone if the
comparison asks for a change of the simulation:

    bash simulation/campaign/launch_pions.sh e2                # check the printout; then with --submit

Output: `pid/<name>_{digi,nodigi}/*.valtree.root` (hits and shower variables) and `trees/ecal_<name>{,_simple}.root`.
More statistics: a new campaign and seed offset (the same offset repeats the events), e.g.

    E2_CAMPAIGN=pion_E2_v2 E2_SEED=120000000 NEVENTS=500000 bash simulation/campaign/launch_pions.sh e2 --out <your EOS folder>

Offsets already used: 60M muon_v1, 80M pion_E2_v1, 90M muon45_v1, 100M electron_E2_v1, 110M pion_templates_v1,
120M pion_E2_v2.

Seeds are offset + 1000 x point + chunk: keep to at most 1000 chunks (2M events) per energy, or they repeat between
points.

## 3. More electrons at E2 (52, 74, 99 GeV, th230)

final_v11 has the statistics of the data runs (digitised, shower-like): 147 895 events at 52 GeV (run 28) and 45 987 at
74 GeV (run 29); there is no 99 GeV run at E2. `simulation/campaign/electron_points_E2.txt` has the tuned guns of the
first two and an assumed one at 99 GeV:

    python3 simulation/campaign/make_sim_dag.py --campaign electron_E2_v1 --nevents 200000 --seed-offset 100000000 \
        --points simulation/campaign/electron_points_E2.txt --out <your EOS folder>   # then with --submit

Tests: `pytest tests/control/test_pion_samples.py`.
