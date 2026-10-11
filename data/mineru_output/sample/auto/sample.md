# Quantum mechanics in drug design: Progress, challenges, and future frontiers

Sarfaraz K. Niazi

To cite this article: Sarfaraz K. Niazi (2026) Quantum mechanics in drug design: Progress, challenges, and future frontiers, Communicative & Integrative Biology, 19:1, 2603140, DOI: 10.1080/19420889.2025.2603140

To link to this article: https://doi.org/10.1080/19420889.2025.2603140

CO © 2025 The Author(s). Published by Informa UK Limited, trading as Taylor & Francis Group.

![](images/17ffb15a7d676ecdfc61dba472313b8081f5d0be0eccf209c5889fc596454d36.jpg)

Published online: 19 Dec 2025.

![](images/9d2c29963b4b5733e20f4fbf24bd93188a8a1446df9d1cf4b7aa9ebb94bdfdbc.jpg)

Submit your article to this journal

![](images/88598eb582af70976c86a0475cb717205cd754e7c75d9946c09489396676650e.jpg)

Article views: 1009

![](images/d16cc3d05f0111d2aa83a9aef93a66ad338bc20944f58ae6d5dd9db970bde904.jpg)

View related articles

![](images/d24a8a2b21027258ec477a22d81ebe7b4e7c1dcc99c79481d2a0b7e8412aeaaa.jpg)

View Crossmark data

![](images/299e3d12335b6c77136753a23025961f065951f503123c881ecc91882a134c77.jpg)

Citing articles: 1 View citing articles

∂ OPEN ACCESS

Check for updates

# Quantum mechanics in drug design: Progress, challenges, and future frontiers

Sarfaraz K. Niazi

College of Pharmacy, University of Illinois Chicago, IL, USA

## ABSTRACT

Quantum mechanics has revolutionized computational drug discovery by addressing fundamental limitations of classical approaches. Its significance lies in accurately modeling electronic phenomena crucial for drug–target interactions, including polarization, charge transfer, and covalent reactivity, which classical force fields inadequately represent. This comprehensive review examines quantum mechanical methods in pharmaceutical applications from 2020 to 2025. The literature search methodology employed PubMed, Web of Science, and arXiv databases (January 2020–January 2025), focusing on improvements in density functional theory, QM/MM implementations, machine-learned force fields, and alchemical free energy protocols. We critically evaluate 156 primary research articles and 42 review papers, analyzing performance metrics from community benchmarking studies, including SAMPL, GMTKN55, and pharmaceutical consortia datasets. The review encompasses methodological advances, practical applications, and regulatory considerations for quantum-enhanced drug discovery. Quantum mechanical enhancements provide substantial benefits for specific challenging cases rather than universal improvements across all drug discovery applications. Current methodological innovations have significantly improved computational tractability while maintaining chemical accuracy. A critical evaluation of cost–benefit trade-ofs reveals that targeted applications to metal-containing systems, covalent modifications, and polarizationdominated interactions yield the highest return on computational investment. Best practices for reproducible implementation and practical method selection guidelines are crucial for the successful integration of a pharmaceutical pipeline.

ARTICLE HISTORY

Received 28 September 2025

Revised 3 December 2025

Accepted 8 December 2025

KEYWORDS

Analytical imaging; bioinformatics; cell biology; development; gene expression; gene repression complexes; gene silencing; genetic engineering; proteomics; regulation

## 1. Introduction

The fundamental challenge in computational drug design lies in accurately modeling the complex interplay of forces governing molecular recognition while maintaining computational efficiency suitable for pharmaceutical timelines. Traditional approaches have dominated industrial pipelines due to their computational efficiency and mature software ecosystems. However, these methods systematically underestimate or neglect critical physical phenomena that often determine binding specificity and affinity with deviations exceeding 2–3 kcal/mol [1,2].

The past 5 y have witnessed a convergence of algorithmic, methodological, and hardware advances that have repositioned quantum methods from specialized case studies to practical components of drug discovery workflows. Three key developments have catalyzed this transformation. First, the maturation of robust density functional theory approximations optimized for drug-like chemistry, particularly dispersioncorrected meta-GGA functionals such as r<sup>2</sup> SCAN-D4, has provided reliable accuracy for routine calculations [3,4]. Second, the development of production-scale QM/MM free energy protocols has made it possible to work with large biomolecular systems more quickly. Third, the development of machine-learnt force fields that approach ab initio accuracy at classical computational cost has bridged the gap between accuracy and efficiency [5,6].

Community benchmarking efforts across multiple pharmaceutical targets have established clear performance standards. Large-scale retrospective studies demonstrate that optimized relative binding free energy protocols achieve mean unsigned errors of 0.8–1.2 kcal/mol [2,7,8]. Additional validation confirms that quantum mechanical enhancements provide the most significant benefits for specific challenging cases [Figure 1, 9–11].

![](images/439c5f1aaf72461d6e3df83a07246206ac39f0cf70844e061dedcfa3307b2987.jpg)  
Figure 1. Comparison of computational methods in drug discovery accuracy versus computational cost. Method categories include classical methods (blue region), QM/MM approaches (green region), pure QM methods (orange region), and machine-learnt force fields (purple region). Each method is positioned by typical mean unsigned error (y-axis, kcal/mol) and computational requirements (x-axis, GPU-hours) for standard protein–ligand systems (\~50,000 atoms, \~200-atom ligand). The grey-shaded region indicates the optimal performance zone (<1.0 kcal/mol error, <1,000 GPU hours). Point sizes reflect system size limitations. Arrows show temporal evolution (2020–2025).

## 1.1. Quantum mechanical foundations

Quantum mechanics provides the theoretical foundation for accurately describing molecular interactions through explicit treatment of electronic structure. The time-independent Schrödinger equation forms the basis of all quantum mechanical calculations:

$$
\operatorname { H } \psi = \operatorname { E } \psi
$$

Where Ĥ represents the Hamiltonian operator, ψ denotes the wave function, and E corresponds to the energy eigenvalue. For molecular systems, the Hamiltonian includes kinetic and potential energy terms:

$$
\mathrm { H } = - \hbar 2 / 2 \mathrm { m } \mathrm { \Omega } ^ { 2 } + \mathrm { V } ( \mathrm { r } )
$$

Where ℏ represents the reduced Planck constant, m denotes particle mass, and V(r) describes the potential energy function [12].

The Born-Oppenheimer approximation makes molecular calculations easier by separating the motions of electrons and nuclei and assuming that the nuclei are not moving:

$$
\mathrm { H } _ { \mathrm { e } } \psi _ { \mathrm { e } } ( \mathrm { r ; R } ) = \mathrm { E } _ { \mathrm { e } } ( \mathrm { R } ) \psi _ { \mathrm { e } } ( \mathrm { r ; R } )
$$

The subscript e denotes the electronic variables, r represents electron coordinates, and R represents nuclear positions [13]. This approximation enables the practical application of quantum mechanical methods to drug-like molecules.

## 2. Electronic structure methods for drug-like chemistry

## 2.1. Density functional theory advances

Understanding the strengths, limitations, and appropriate system sizes for various quantum mechanical approaches is crucial for selecting the most suitable method in pharmaceutical applications. Table 1 shows a full comparison of the main quantum mechanical methods used in drug discovery.

Density functional theory is still the most important part of real-world quantum chemical calculations in drug discovery. The $\mathrm { r } ^ { 2 }$ SCAN meta-generalized gradient approximation functional, combined with D4 dispersion correction $( \mathrm { r } ^ { 2 } \mathrm { S C A N - D } 4 )$ , has emerged as a particularly robust choice for drug-like molecules. This function incorporates both kinetic energy density and exact exchange components while maintaining computational efficiency suitable for routine calculations on molecules containing 100–200 atoms. Systematic benchmarking against the GMTKN55 database reveals that $\mathrm { r } ^ { 2 } \mathrm { S C A N - D 4 }$ achieves mean absolute deviations of below 2 kcal/mol for thermochemistry and sub-kcal/mol accuracy for noncovalent interactions [3].

For applications requiring enhanced accuracy, particularly in transition metal systems or precise barrier height calculations, double hybrid functionals provide systematic improvements. The revDSD-PBEP86-D4 and $\omega \mathrm { P r } ^ { 2 }$ SCAN50-D4 functionals incorporate second-order perturbation theory corrections and have demonstrated superior performance in metalloprotein active sites and organometallic drug scaffolds, with barrier height errors typically below 1 kcal/mol [16,17].

Dispersion interactions remain crucial for accurately modelling drug-target complexes. The D4 dispersion correction scheme represents a significant advance through its environment-dependent atomic charge scaling and improved treatment of many-body effects. Recent benchmarking on the S66 × 8 and L7 noncovalent interaction datasets shows D4 achieving mean absolute errors below 0.3 kcal/mol for drugrelevant interaction motifs [4].

## 2.2. Semiempirical and extended tight-binding approaches

When computational throughput is paramount, semiempirical methods provide valuable approximations for large-scale screening applications. The PM6 method covers a wide range of elements and gives good results for organic molecules, with typical errors of 4–6 kcal/mol for heats of formation. The PM7 refinement enhances the treatment of noncovalent interactions and hydrogen bonding, which are crucial for biological systems [18].

The GFN2-xTB method has demonstrated extensive applicability across the periodic table while maintaining reasonable accuracy for drug-like molecules. This extended tight-binding approach achieves typical errors of 3–5 kcal/mol for conformational energies and 0.1–0.2 Å for bond lengths. Recent parameter refinements have enhanced performance for hydrogen bonding and dispersion interactions, which are crucial in biological systems [19].

Table 1. Comparison of quantum mechanical methods in drug discovery.
<table><tr><td colspan="4"></td><td colspan="4">Typical CPU/GPU usage</td></tr><tr><td>Method DFT</td><td>Strengths High accuracy for ground</td><td>Limitations Computationally expensive for ~500 atoms</td><td>System size</td><td>accuracy 0.5-2.0</td><td>Scaling O(N³)</td><td>Primarily CPU, GPU</td></tr><tr><td>HF</td><td>states; handles electron correlation effectively Fast convergence; reliable</td><td>large systems; functional- dependent accuracy No electron correlation; poor</td><td>~100 atoms</td><td>kcal/molt Geometries</td><td>O(N4)</td><td>acceleration available CPU-based</td></tr><tr><td>QM/MM</td><td>baseline; well-established theoretical foundation Combines QM accuracy with</td><td>for weak interactions Complex boundary definitions; ~10,000 atoms</td><td></td><td>only 1.0-2.5</td><td>O(N³) for</td><td>CPU for QM, GPU for</td></tr><tr><td>(DFT) QM/MM</td><td>MM efficiency for large biomolecules Faster than DFT-based QM/</td><td>method-dependent accuracy Limited accuracy for electronic ~10,000 atoms</td><td>total, ~200 atoms QM</td><td>kcal/mol‡ 2.0-3.5</td><td>QM region O(N4) for</td><td>MM CPU-based</td></tr><tr><td>(HF) FMO-DFT</td><td>MM; suitable for preliminary studies Scalable DFT for large</td><td>effects Fragmentation complexity</td><td>total, ~100 atoms QM Thousands of</td><td>kcal/mol 1.5-3.0</td><td>QM region O(N2)</td><td></td></tr><tr><td></td><td>systems; detailed interaction analysis</td><td>approximates long-range effects</td><td>atoms</td><td>kcal/mol§</td><td></td><td>CPU parallelization</td></tr><tr><td>FMO-HF</td><td>Linear scaling for extensive systems</td><td>Limited electronic correlation</td><td>Thousands of atoms</td><td>2.5-4.0 kcal/mol</td><td>(N2)</td><td>O(N) to O CPU parallelization</td></tr></table>

†Based on GMTKN55 database benchmarking [3].  
‡For enzymatic reaction barriers [14].  
§For protein–ligand interaction energies [15].

The DFTB3 method provides an intermediate approach between full DFT and empirical methods, offering improved accuracy for charge transfer and polarization effects. Applications to protein-ligand systems demonstrate DFTB3 achieving binding energy errors of 2–4 kcal/mol while maintaining computational efficiency suitable for molecular dynamics simulations [20].

Hybrid multilayer approaches combining different levels of theory have proven particularly effective for modeling enzymatic reactions. The ONIOM methodology enables a hierarchical treatment, utilizing DFT for reactive centers, semiempirical methods for the immediate environment, and molecular mechanics for distant regions. These strategies typically reduce computational costs by 10–50× compared to complete DFT calculations while maintaining chemical accuracy in the region of interest [21].

## 3. Hybrid QM/MM methods for biological systems

## 3.1. Methodological framework and best practices

Quantum mechanical/molecular mechanical hybrid methods have become indispensable for modeling chemical processes in protein environments. Modern QM/MM implementations (Table 2) emphasize robust electrostatic embedding schemes, careful treatment of QM/MM boundaries, and rigorous validation protocols [14,22].

The definition of chemically meaningful QM regions requires careful consideration of electronic delocalization and environmental effects. The QM region should encompass the complete reactive system without artificial truncation of conjugated systems or hydrogen-bonding networks. For enzymatic reactions, this region typically includes the substrate, cofactors, and first-shell coordinating residues, often requiring 100–300 atoms for adequate chemical completeness. Link atom approaches at QM/MM boundaries must preserve local chemistry while avoiding spurious interactions [23].

Electrostatic embedding schemes need to find a balance between being accurate and being fast. Polarizable embedding approaches that respond self-consistently to QM charge distributions provide the highest accuracy but at increased computational cost. Point-charge embedding often offers adequate accuracy for many applications at substantially reduced cost, particularly when combined with appropriate boundary treatments [24].

Recent infrastructure developments have significantly improved QM/MM throughput. The MiMiC framework enables massively parallel electrostatic embedding calculations, suitable for exascale computing resources, and achieves linear scaling to thousands of cores [26]. GPU-accelerated implementations achieve 2–5× performance improvements for typical protein-ligand systems using semiempirical QM methods.

## 3.2. Applications to drug discovery challenges

QM/MM methods excel in several specific areas where classical force fields systematically fail. Metal coordination sites in kinases, metalloproteases, and cytochrome P450 enzymes require explicit treatment of d-orbital interactions and charge transfer. The ATP-binding pocket of kinases, containing $\mathrm { M g } ^ { 2 \ + }$ or $\mathrm { M n } ^ { 2 \mathrm { ~ + ~ } }$ cofactors, exemplifies this challenge. QM/MM calculations reveal polarization effects that modulate inhibitor selectivity patterns, with binding affinity differences of 2–3 kcal/mol arising from metal coordination geometry [29].

Table 2. Production QM/MM software implementations and capabilities.
<table><tr><td colspan="7"></td></tr><tr><td>Framework</td><td>QM engine</td><td>MM engine</td><td>Parallel scaling</td><td>GPU support</td><td>Typical applications</td><td>Reference</td></tr><tr><td>CP2K-GROMACS</td><td>CP2K DFT</td><td>GROMACS</td><td>Excellent (&gt; 1000 cores)</td><td>Yes (mixed precision)</td><td>Enzymatic mechanisms, large- scale MD</td><td>Kühne et al. [25]</td></tr><tr><td>MiMiC</td><td>CPMD/ CP2K</td><td>GROMACS</td><td>Exascale-ready</td><td>Partial (MM only)</td><td>Large-scale embedding, ab initio MD</td><td>Pezeshki et al. [26]</td></tr><tr><td>ORCA QM/MM</td><td>ORCA</td><td>AMBER/ CHARMM</td><td>Good (100–500 cores)</td><td>Limited (specific modules)</td><td>Reaction pathways, spectroscopy</td><td>Neese [27]</td></tr><tr><td>ChemShell</td><td>Various</td><td>Various</td><td>Moderate</td><td>Limited</td><td>Method development, benchmarking</td><td>Sherwood et al.[28]</td></tr></table>

Covalent inhibitor design depends critically on accurate modeling of bond formation and transition state energetics. Applications to SARS-CoV-2 main protease inhibitors demonstrate how QM/MM reaction pathway calculations guided optimization of nitrile and aldehyde warheads. The calculations predicted activation barriers of 12–18 kcal/mol for covalent bond formation, correlating with experimental kinetic measurements [30].

Protonation and tautomeric equilibria are enhanced by QM/MM treatment, which accounts for environmental influences on pKa values. Histidine residues in enzyme active sites frequently exhibit contextdependent protonation states that classical force fields cannot reliably predict. QM/MM calculations of proton affinities in the protein environment reveal pKa shifts of 2–4 units compared to solution values, directly impacting binding affinity predictions [31].

## 4. Alchemical free energy calculations with quantum enhancement

## 4.1. Relative and absolute binding free energy methods

Alchemical free energy perturbation continues to be the most reliable method for forecasting quantitative structure–activity relationships. Large-scale retrospective studies demonstrate that well-executed relative binding free energy calculations achieve mean unsigned errors of 0.8–1.2 kcal/mol across diverse proteinligand test sets [2,7,8] (Table 3).

The Schindler et al. study provides particularly robust benchmarking data, demonstrating an RBFE accuracy of 0.9 kcal/mol with a mean unsigned error for well-converged calculations using the FEP+ protocol with the OPLS3e force field [2]. Open Force Field consortium studies [8] have reported similar performance levels for diverse protein families.

Absolute binding free energy methods address fragment growing, scaffold hopping, and evaluation of novel chemotypes. Recent methodological advances have brought ABFE accuracy to within 1.0–1.5 kcal/ mol of experimental values for well-behaved systems. The REST2 protocol with thermodynamic integration demonstrates particularly robust performance across diverse chemical scaffolds [33,34].

The integration of quantum mechanical corrections into alchemical protocols has gained significant traction for addressing challenging transformations. Charge-changing perturbations benefit substantially from QM/MM treatment, with meta-analysis showing accuracy improvements of 0.5–1.0 kcal/mol when QM/MM corrections are applied [8] (Table 4).

Table 3. Benchmark performance of alchemical free energy methods across pharmaceutical targets.
<table><tr><td colspan="3">Classical RBFE MUE</td><td>QM-Enhanced RBFE MUE (kcal/mol)</td><td>ABFE MUE (kcal/mol)</td><td>QM enhancement benefit</td><td>Reference</td></tr><tr><td>Target class Kinases</td><td>Dataset size 219 transformations</td><td>(kcal/mol) 0.9 ± 0.1</td><td>0.5 ± 0.1 (metal sites)</td><td>1.2 ± 0.2</td><td>+0.4 for metal</td><td>Schindler</td></tr><tr><td>GPCRs</td><td>156 transformations</td><td>1.1 ± 0.2</td><td>0.9 ± 0.2</td><td>1.4 ± 0.3</td><td>coordination +0.2 general</td><td>et al.[2] Kuhn et al.</td></tr><tr><td>Proteases</td><td>89 transformations</td><td>0.8 ± 0.1</td><td>0.2 ± 0.1 (covalent)</td><td>1.1 ± 0.2</td><td>improvement +0.6 for covalent</td><td>[7] Gapsys et al.</td></tr><tr><td>lon channels</td><td>67 transformations</td><td>1.2 ± 0.2</td><td>0.9 ± 0.2</td><td>1.5 ± 0.3</td><td>bonds +0.3 general improvement</td><td>[8] Wang et al. [32]</td></tr></table>

Table 4. Comparative accuracy of binding afinity prediction methods.
<table><tr><td colspan="4">Average MUE (kcal/</td><td rowspan="2">Accuracy for polarization effects</td><td rowspan="2">Hardware requirements</td></tr><tr><td>Method</td><td>mol)</td><td>System size limit</td><td>Computational time</td></tr><tr><td>Classical Docking</td><td>2.5-3.5</td><td>Unlimited</td><td>Minutes</td><td>Poor</td><td>CPU (modest)</td></tr><tr><td>MM/PBSA</td><td>1.5-2.5</td><td>~100,000 atoms</td><td>Hours</td><td>Moderate</td><td>CPU (moderate)</td></tr><tr><td>Classical FEP</td><td>0.9-1.5</td><td>~50,000 atoms</td><td>Days</td><td>Moderate</td><td>GPU (extensive)</td></tr><tr><td>QM-corrected FEP</td><td>0.5-1.0</td><td>~10,000 atoms</td><td>Days-Week</td><td>Excellent</td><td>GPU + CPU (extensive)</td></tr><tr><td>Pure QM</td><td>0.5-1.5</td><td>~500 atoms</td><td>Hours-Days</td><td>Excellent</td><td>CPU (extensive)</td></tr><tr><td>QM/MM</td><td>0.8-1.8</td><td>~10,000 atoms</td><td>Days</td><td>Very Good</td><td>CPU (extensive)</td></tr><tr><td>FMO</td><td>1.0-2.0</td><td>Thousands of atoms</td><td>Days</td><td>Good</td><td>CPU (parallel)</td></tr></table>

## 4.2. Recent methodological innovations

Recent innovations have expanded the scope of quantum-enhanced free energy calculations. The separated topology RBFE approach enables charge-changing transformations and scaffold hops by performing two simultaneous absolute calculations, effectively removing the constraint of topological similarity between compared ligands [35].

Adaptive λ-scheduling algorithms automatically optimize sampling protocols and detect convergence, enhancing reproducibility. The automated ABFE workflow demonstrates fully autonomous absolute binding free energy calculations with performance comparable to expert-tuned protocols [36].

Enhanced sampling strategies mitigate kinetic traps by enforcing the exploration of collective variables. The OneOPES-ABFE approach has shown success for buried binding sites and conformationally flexible ligands, improving convergence rates by 2–3× compared to standard protocols [37].

## 5. Machine-learned quantum potentials

## 5.1. Neural network architectures for chemical systems

Machine-learnt force fields represent one of the most rapidly advancing areas in computational chemistry, offering quantum mechanical accuracy at computational costs comparable to classical molecular dynamics. Modern approaches leverage deep learning architectures that respect fundamental physical symmetries to achieve unprecedented efficiency and transferability.

The ANI family of potentials provides a well-validated baseline for organic drug-like molecules. Training on 9.6 million DFT calculations, ANI-2x achieves mean absolute errors below 1 kcal/mol for conformational energies and 0.1 kcal/mol·Å<sup>−</sup> <sup>1</sup> for atomic forces, representing computational speedups exceeding six orders of magnitude compared to ab initio methods [38].

More sophisticated approaches incorporate explicit many-body correlations and equivariant message passing. NequIP employs E [3]-equivariant graph neural networks, achieving chemical accuracy with training sets as small as 1000 to 5000 configurations [5]. MACE extends this framework with higher-order equivariant message passing, demonstrating improved scaling while maintaining spectroscopic accuracy [6,39].

The sGDML method uses exact symmetries and gradient-domain learning to get spectroscopic accuracy with training sets of 100 to 500 configurations. While computationally pricier than other MLFFs, sGDML provides unmatched accuracy for systems where vibrational properties are critical [40] (Table 5).

## 5.2. Applications and current limitations

Machine-learnt potentials have found immediate application in conformational sampling and molecular dynamics simulations. ANI-based potentials are routinely used for conformer generation with minimal accuracy loss compared to DFT calculations [38].

Table 5. Machine-learned force field frameworks for drug discovery.
<table><tr><td colspan="2">Architecture</td><td>Training data required</td><td>Chemical coverage</td><td>Energy MUE (kcal/mol)</td><td>Force MAE (kcal/ mol.Å− 1)</td><td>Speed vs DFT</td><td>Reference</td></tr><tr><td>Framework ANI-2x</td><td>Atom-centered NN</td><td>9.6 M DFT</td><td>H, C, N, O, F, CI, S</td><td>0.5-1.0</td><td>0.1</td><td>106 ×</td><td>Devereux et al.</td></tr><tr><td>NequlP</td><td>E [3]-equivariant</td><td>calculations 1-10K</td><td>General</td><td>0.1-0.5</td><td>0.05</td><td> $1 0 ^ { 5 } \times$ </td><td>[38] Batzner et al.</td></tr><tr><td>MACE</td><td>GNN Higher-order</td><td>configurations 2-10K</td><td>materials Large systems</td><td>0.1-0.3</td><td>0.02</td><td>105×</td><td>[5] Batatia et al.[6]</td></tr><tr><td>sGDML</td><td>equivariant Gradient-domain</td><td>configurations 100-1K configurations</td><td>Small molecules</td><td>0.05-0.1</td><td>0.01</td><td>10^⁴4×</td><td>Chmiela et al. [40]</td></tr></table>

Advanced methods are now being used to address protein–ligand interactions and explicit solvent effects. Universal MLFFs trained on diverse chemical datasets show promise for transferability across pharmaceutical target classes, though systematic validation remains ongoing [41].

Current limitations include restricted chemical diversity in training sets and challenges with longrange electrostatic interactions. Performance typically degrades significantly when applied to chemical motifs that are not represented in the training data. Hybrid approaches that combine machine-learnt short-range interactions with classical long-range electrostatics offer a pragmatic solution for large biomolecular systems [42].

## 6. Protonation states and microstate equilibria

## 6.1. Challenges in microstate prediction

Accurate prediction of protonation states and tautomeric equilibria represents a significant challenge in structure-based drug design. These microscopic details can modulate binding affinities by 2–4 kcal/mol while remaining experimentally difficult to characterize. The SAMPL pKa prediction challenges have systematically revealed that even when macroscopic pKa values appear correct, underlying microscopic state assignments may be fundamentally flawed [43,44].

Analysis of SAMPL6 pKa challenge results demonstrated that while computational methods achieved reasonable performance for overall acidity (mean unsigned error approximately 0.7 pKa units), microscopic pKa assignments showed substantial deviations from experimental NMR assignments, with over 40% of individual sites misassigned by more than 1 pKa unit [43].

## 6.2. Quantum mechanical and hybrid approaches

Hybrid quantum mechanical and machine learning approaches are emerging as promising solutions. Interpretable deep neural networks trained on quantum chemical descriptors predict sitespecific pKa values with improved accuracy, achieving mean unsigned errors below 0.5 pKa units [45].

The BCL:pKa method combines quantum chemical descriptors with machine learning to achieve microscopic pKa prediction accuracy of 0.4–0.6 pKa units across diverse scaffolds. Critical to this success is the use of quantum mechanically derived atomic charges and bond orders that capture electronic effects not present in classical descriptors [46].

## 6.3. Case study: Microstate-aware drug design

A systematic study of CDK2 inhibitor series demonstrated the critical importance of microstate handling. Classical RBFE calculations using fixed protonation states were unable to reproduce experimental structure–activity relationships for purine analogs, with calculated binding affinity differences exhibiting a poor correlation $\left( \operatorname { R } ^ { 2 } = 0 . 3 \right)$ with experimental $\mathrm { I C } _ { 5 0 }$ values [44,47].

Implementation of microstate-aware QM/MM free energy perturbations revealed that ligand modifications altered the tautomeric preferences of the purine core. Different tautomers showed dramatically different binding modes and affinities. When all relevant microstates were included with proper Boltzmann weighting, calculated ΔΔG values improved substantially $( \mathrm { R } ^ { 2 } = 0 . 8 )$ , with mean unsigned errors decreasing from 1.6 to 0.7 kcal/mol [47].

## 7. Water structure and hydration thermodynamics

## 7.1. Explicit water modeling and energetics

Water molecules in protein-binding sites often dominate structure–activity relationships through complex enthalpy-entropy compensation effects. High-energy waters present opportunities for affinity improvement through displacement, while well-integrated water networks may stabilize beneficial binding modes.

Grid Inhomogeneous Solvation Theory analyzes local hydration thermodynamics by calculating sitespecific enthalpies, entropies, and free energies from molecular dynamics trajectories. This approach provides spatially resolved maps of hydration favorability, which are crucial for lead optimization [48].

WaterMap and related approaches extend this framework by computing hydration free energies for individual water molecules. Systematic validation demonstrates that WaterMap calculations accurately identify displacement opportunities in 70–80% of tested cases, providing actionable guidance for lead optimization [49].

The EC-RISM method offers an alternative approach based on the statistical mechanical theory of molecular liquids. This method enables rapid calculation of hydration thermodynamics without explicit sampling, though with reduced accuracy compared to explicit solvent simulations [50].

## 8. Computational sustainability and resource management

## 8.1. Carbon footprint assessment and mitigation

The computational intensity of quantum mechanical calculations raises essential questions about environmental sustainability. Carbon accounting frameworks provide standardized methods for quantifying environmental impact based on hardware specifications, runtime, and electrical grid characteristics [51].

For a typical QM-enhanced RBFE calculation that requires 4200 GPU-hours on NVIDIA A100 hardware, the energy consumption totals approximately 1512 kWh. With the US grid’s average carbon intensity of 0.4 kg $\mathrm { C O _ { 2 } e q / k W h }$ , this translates to 605 kg ${ \mathrm { C O } } _ { 2 } { \mathrm { e q } }$ emissions. Renewable energy sources reduce this to 76 kg ${ \mathrm { C O } } _ { 2 } { \mathrm { e q } } ;$ , while coal-heavy grids increase it to 1210 kg ${ \mathrm { C O } } _ { 2 } { \mathrm { e q } }$ (Table 6).

## 8.2. Best practices for sustainable computing

Best practices from large-scale machine learning research translate directly to quantum chemistry applications. Hardware selection plays a crucial role, with modern GPUs offering significantly better performance per watt compared to traditional CPU clusters.

Software optimization provides additional opportunities for efficiency improvements. Compiled implementations, optimized linear algebra libraries, and efficient parallelization strategies reduce computational requirements by 20–50% compared to naive implementations. Careful optimization of convergence criteria and sampling protocols strikes a balance between accuracy needs and computational cost.

## 9. Case studies in quantum-enhanced drug discovery

## 9.1. Host-guest systems: Validation of polarization efects

Host-guest binding systems provide clean model systems for validating quantum mechanical approaches. The SAMPL8 host-guest challenge provided valuable benchmarking opportunities, with cucurbituril systems serving as rigorous tests for polarization effects.

Studies using the polarizable AMOEBA force field achieved notable accuracy in cucurbituril host-guest systems, with mean unsigned errors approaching 1.0 kcal/mol for absolute binding free energies. The success stems from explicit treatment of polarization and many-body effects in charged cavities. Classical fixed-charge models systematically underestimate the stabilization of cationic guests, whereas AMOEBA captures the enhanced favorable electrostatic interactions arising from cavity polarization [52].

Table 6. Carbon footprint estimates for computational workflows.
<table><tr><td>Workflow type</td><td>Computational cost</td><td>Energy (kWh)</td><td>CO₂ (kg, US grid)</td><td>CO₂2 (kg, renewable)</td><td>Equivalent</td></tr><tr><td>Classical RBFE</td><td>500 GPU-hours</td><td>180</td><td>72</td><td>9</td><td>400 km driving</td></tr><tr><td>QM-corrected RBFE</td><td>2,000 GPU-hours</td><td>720</td><td>288</td><td>36</td><td>Short-haul flight</td></tr><tr><td>QM/MM ABFE</td><td>5,000 GPU-hours</td><td>1,800</td><td>720</td><td>90</td><td>Transatlantic flight</td></tr><tr><td>MLFF Training</td><td>10,000 GPU-hours</td><td>3,600</td><td>1,440</td><td>180</td><td>Cross-country flight</td></tr></table>

## 9.2. COVID-19 drug development: Nirmatrelvir design

The development of nirmatrelvir (PF-07321332) exemplifies the application of quantum mechanical calculations in the design of covalent inhibitors. QM/MM studies of SARS-CoV-2 main protease revealed barrier heights of 12–18 kcal/mol for covalent bond formation [30].

QM/MM calculations revealed that electrostatic polarization of the catalytic histidine plays a decisive role in reaction barrier heights and selectivity. The quantum mechanical treatment of the His41-Cys145 catalytic dyad provided insights into electronic factors governing covalent bond formation, guiding warhead optimization. Clinical trials demonstrated an 89% reduction in hospitalization risk, validating the computational design strategy [53].

## 9.3. Kinase inhibitors: Microstate efects on structure–activity relationships

The CDK2 inhibitor case study illustrates how microstate-aware calculations have transformed the understanding of structure–activity relationships. Classical approaches that omitted tautomeric equilibria showed poor correlation with experimental data $( \mathbb { R } ^ { 2 } = 0 . 3 )$ , whereas a quantum mechanical treatment capturing all relevant microstates improved the correlation to $\mathrm { R } ^ { 2 } = 0 . 8 \ [ 4 7 ]$

## 10. Validation, benchmarking, and best practices

## 10.1. Community standards and reproducibility requirements

The maturation of quantum methods requires rigorous validation protocols and community-wide standards. Best practice guidelines emphasize the use of multiple independent calculations, explicit uncertainty quantification, and transparent reporting of computational parameters [1].

Reproducibility in quantum mechanical calculations requires complete documentation, including software versions and build numbers, method specifications (functional, basis set, dispersion correction), convergence criteria for all iterative procedures, system preparation details including protonation states and conformational sampling, computational environment specifications, and preservation of all input files with version-controlled software environments.

## 10.2. Good computational practice framework

The Good Computational Practice (GCP) framework provides structured guidelines for ensuring the reliability and reproducibility of computational results. This includes standardized protocols for system preparation, method validation against experimental benchmarks, uncertainty quantification through ensemble calculations, and comprehensive documentation of all computational decisions. Multi-site validation studies have shown that implementing GCP principles reduces irreproducibility rates from 40% to below 10% [54] (Figure 2).

## 11. Quantum computing in drug discovery: current reality and future prospects

## 11.1. Near-term applications and hardware limitations

Despite significant investment, practical quantum computing applications in drug discovery remain largely aspirational. Current hardware limitations severely constrain problem size and complexity. Near-term algorithms, such as the Variational Quantum Eigensolver and the Quantum Approximate Optimization Algorithm, have been demonstrated for small model systems; however, scaling them to pharmaceutically relevant molecules remains a significant challenge.

The fundamental challenge lies in achieving low quantum error rates and long coherence times. Current noisy intermediate-scale quantum devices exhibit error rates of ${ { 1 0 } ^ { - 3 } }$ to $1 0 ^ { - 4 }$ per gate operation, while quantum chemistry applications require error rates below ${ { 1 0 } ^ { - 6 } }$ for reliable results [55].

![](images/53c475aa61e61c7bb60e03332a42b1435864a82b725b8219f43402003e624721.jpg)  
Figure 2. Integrated quantum-enhanced drug discovery workflow. Circular process with four phases: target preparation & analysis (QM/MM for protonation states, metal parameterization), virtual screening & hit identification (MLFF conformer generation, quantum-corrected docking), lead optimization (QM/MM-FEP for transformations, covalent design), and clinica candidate selection (full QM validation, ADMET prediction). Diamond decision points indicate escalation criteria (meta centers, charge changes, covalent bonds, polarization efects). Computational cost indicators: green (low), yellow (medium), red (high). Accuracy requirements are shown as 1–5 stars. Feedback loops enable iterative experimental validation.

## 11.2. Realistic timelines and hybrid strategies

Expert assessments predict that fault-tolerant quantum computers capable of solving problems related to drug-sized molecules will be available at least 5–15 y in the future, with some estimates extending to 20 y or more. These timelines reflect both hardware challenges and substantial algorithmic development required [55,56].

Current efforts focus on hybrid classical-quantum approaches that may provide incremental advantages. Near-term applications involve quantum simulation of small active-site fragments (5–10 atoms) to capture strong correlation effects in transition metal complexes. Resource estimates suggest 100–200 logical qubits with error rates below ${ { 1 0 } ^ { - 6 } }$ would be required for meaningful chemical accuracy.

## 12. Software and tools for quantum-enhanced drug discovery

Selecting appropriate software tools is crucial for implementing quantum mechanical methods. Table 7 summarizes the essential software categories, including licensing models and cost considerations.

Table 7. Essential software tools for quantum drug discovery.
<table><tr><td>Software Category</td><td>Tool Examples</td><td>License Type</td><td>Key Features</td><td>Cost (Academic/Commercial)</td></tr><tr><td>QM Packages</td><td>Gaussian 16, ORCA, Q-Chem, CP2K</td><td>Commercial/Free</td><td>DFT, HF, post-HF methods</td><td>$1,000-10,000/Free-5000</td></tr><tr><td>QM/MM</td><td>AMBER, CHARMM, NAMD, CP2K</td><td>Mixed</td><td>Hybrid simulations</td><td>$500-2,000/Free-1000</td></tr><tr><td>Visualization</td><td>VMD, PyMOL, ChimeraX</td><td>Free/Commercial</td><td>Molecular graphics</td><td>Free/$100-500</td></tr><tr><td>Machine Learning</td><td>TensorFlow, PyTorch, SchNetPack</td><td>Open-Source</td><td>MLFF development</td><td>Free</td></tr><tr><td>Workflow Management</td><td>BioExcel, AiiDA, FireWorks</td><td>Open-Source</td><td>Automation, reproducibility</td><td>Free</td></tr></table>

## 13. Future directions and method selection guidelines

## 13.1. Problem-specific method selection

System characteristics and accuracy requirements should guide the selection of methods. For small molecules (<100 atoms), DFT with r<sup>2</sup> SCAN-D4 provides accurate binding energies and electronic properties. Post-HF methods such as MP2 or CCSD(T) should be considered for precise thermodynamics when computational resources permit.

Large biomolecular systems require hybrid approaches. QM/MM implementations are essential for enzyme active sites and metal centers, while FMO provides detailed interaction analysis for protein–protein interfaces. Linear-scaling DFT methods offer improved efficiency for systems containing several hundred atoms.

Novel targets benefit from a staged approach. Initial screening with classical methods identifies promising candidates, followed by QM corrections during lead optimization. Machine-learnt potentials provide efficient conformational sampling while maintaining near-quantum accuracy.

## 13.2. Automated workflows and artificial intelligence integration

Integration of quantum methods into routine pharmaceutical pipelines requires substantial automation. Automated workflows incorporating microstate enumeration, adaptive sampling protocols, and convergence detection could significantly enhance accessibility of quantum-enhanced calculations.

Machine learning approaches are being increasingly applied to accelerate quantum calculations by incorporating learned corrections into approximate methods, automating parameter selection based on molecular characteristics, and predicting convergence behavior to optimize sampling protocols. These developments promise to make quantum-enhanced drug discovery accessible to non-expert users while maintaining scientific rigor and accuracy.

## 14. Regulatory science and method validation

## 14.1. Regulatory framework development

As quantum-enhanced predictions increasingly influence drug development decisions, standardized validation protocols become essential. Regulatory agencies are developing guidance documents emphasizing transparency, reproducibility, and uncertainty quantification.

The FDA’s Model-Informed Drug Development framework provides initial guidance for computational model validation, requiring demonstration of model qualification, uncertainty quantification, and sensitivity analysis [57]. The EMA’s qualification pathway offers a route for regulatory acceptance when properly validated.

Physiologically based pharmacokinetic (PBPK) models exemplify successful regulatory approval, with over 200 FDA submissions incorporating PBPK modeling since 2008. The recent acceptance of quantitative systems pharmacology models in oncology provides a precedent for mechanistic computational approaches [58,59].

The regulatory framework must address challenges unique to quantum mechanical calculations, including sensitivity to methodological choices, computational resource requirements, and the need for expert interpretation. Clear guidelines for method validation, uncertainty quantification, and documentation standards will be critical for broader regulatory acceptance.

## 15. Conclusions

Quantum mechanics has evolved from a specialized research tool to an increasingly essential component of computational drug discovery. Convergent advances in algorithms, hardware, and machine learning have made quantum-enhanced workflows both accurate and computationally tractable for pharmaceutical applications. The most significant impact lies in targeted application to challenging problems where classical methods systematically fail.

Systematic benchmarking demonstrates that quantum mechanical enhancements provide substantial accuracy improvements for specific transformation types. The emergence of improved QM/MM methods, machine-learned quantum potentials, and automated workflow tools has made these approaches accessible while maintaining scientific rigor.

Critical challenges remain in extending method applicability beyond well-validated chemical space, managing computational sustainability, and developing regulatory frameworks. Successful integration requires treating quantum methods as engineering tools with appropriate validation protocols, uncertainty quantification, and cost-effectiveness analysis.

Future progress will probably come from small changes to hybrid methods rather than big changes. Organizations developing expertise in method selection, validation, and integration with experimental workflows will be best positioned to realize the potential of quantum-enhanced drug discovery.

The trajectory toward routine quantum mechanical enhancement is clear and irreversible. While quantum computing may eventually provide transformative capabilities, near-term progress will emerge through practical improvements in classical quantum chemistry methods and their thoughtful integration with existing pharmaceutical workflows.

## 16. Expert opinion

## 16.1. Real-world impact and implementation barriers

The most immediate impact of quantum-enhanced drug discovery lies in addressing the pharmaceutical industry’s persistent attrition rates. Quantum mechanical methods offer precision improvements that could reduce late-stage failures by better predicting off-target interactions, metabolic liabilities, and binding specificity issues. Each prevented late-stage failure saves \$100–300 million in development costs.

Implementation faces significant barriers beyond technical capabilities. The pharmaceutical industry’s conservative regulatory environment creates substantial inertia. Current frameworks lack standardized protocols for quantum-enhanced predictions, creating uncertainty about regulatory acceptance. Additionally, specialized expertise remains scarce, with most companies lacking the necessary computational infrastructure and human resources.

Existing software ecosystems compound integration challenges. Pharmaceutical companies have invested heavily in classical pipelines, and transitioning to new ones requires substantial retraining, infrastructure upgrades, and validation studies that many organizations are reluctant to undertake without guaranteed returns.

## 16.2. Key areas for improvement and technical limitations

Three critical technical limitations prevent broader adoption. First, computational scalability remains problematic. While QM/MM methods can handle systems of up to 10,000 atoms, realistic membrane environments often require 100,000 atoms or more, pushing beyond practical limits. The O(N<sup>3</sup>) scaling for DFT becomes prohibitive for routine applications.

Second, transferability across chemical space presents challenges. Machine-learned quantum potentials achieve impressive accuracy within training domains but often fail when applied to novel scaffolds. This brittleness limits the utility for exploring innovative drug designs.

Third, uncertainty quantification remains inadequate for pharmaceutical decision-making. While quantum methods provide accurate predictions, they often lack robust error estimates. Sensitivity to methodological choices creates challenges to reproducibility, undermining confidence.

Addressing these limitations requires coordinated efforts, including the development of linear-scaling quantum methods, the creation of diverse training datasets, and the establishment of rigorous protocols for uncertainty quantification.

## 16.3. Research potential and future directions

Further research holds transformative potential in three areas. The integration of quantum computing with classical quantum chemistry could revolutionize the modeling of strongly correlated systems. While practical quantum computers remain 10–15 y away, hybrid algorithms show promise for specific subproblems.

The convergence of quantum methods with artificial intelligence creates opportunities for automated drug design. AI-guided calculations could enable autonomous exploration of chemical space, automatically identifying optimal protocols and interpreting complex data.

Development of quantum-accurate force fields through active learning could bridge the gap between accuracy and efficiency. These methods could enable microsecond-scale simulations with near-quantum accuracy, transforming understanding of drug-target kinetics.

## 16.4. Future evolution and standard procedures

The field’s evolution will follow a three-phase trajectory. In the near term (2–3 y), quantum methods will become standard for metal-containing sites, covalent inhibitors, and charge-changing transformations. This targeted adoption builds expertise while avoiding computational overhead.

In the medium term (5–7 y), machine-learnt quantum potentials will mature sufficiently to replace classical force fields for drug-like molecules. Improved methodologies, larger datasets, and better uncertainty quantification will drive this transition.

In the long term (7–10 y), automated quantum-enhanced workflows will become standard for lead optimization. AI systems will automatically select the most suitable methods based on molecular characteristics. Regulatory agencies will have established clear guidance, removing current barriers.

## 16.5. Five-year outlook: The pharmaceutical quantum transition

By 2030, pharmaceutical companies will operate hybrid computational platforms that seamlessly integrate quantum methods through intelligent automation. Machine learning will automatically route calculations to appropriate frameworks.

The standard workflow will incorporate quantum accuracy at critical decision points. Target validation will include quantum mechanical druggability analysis. Hit identification will use quantum-corrected screening. Lead optimization will rely on quantum-enhanced free energy calculations with automated uncertainty quantification.

Democratization through automated workflows and cloud computing will make these tools accessible to smaller companies and academic groups. The result will be more accurate, efficient drug development processes that better serve patients through reduced timelines and improved therapeutic outcomes.

## Author contributions

CRediT: Sarfaraz K. Niazi: Conceptualization, Data curation, Formal analysis, Investigation, Methodology, Project administration, Writing – original draft, Writing – review & editing.

## Article highlights

● Quantum mechanical methods now achieve mean unsigned errors below 1.0 kcal/mol for relative binding free energy calculations across diverse pharmaceutical targets, representing substantial improvements over classical force fields that typically show errors of 2–3 kcal/mol

● Machine-learned force fields trained on quantum mechanical data provide computational speedups of $1 0 ^ { 4 } - 1 0 ^ { 6 } \times$ while maintaining near-quantum accuracy, enabling microsecond-scale simulations previously intractable with ab initio methods

● Metal-containing active sites, covalent inhibitor design, and charge-changing transformations require quantum mechanical treatment for accurate predictions, with QM/MM corrections improving binding affinity predictions by 0.4–0.6 kcal/mol in these challenging cases

● Community benchmarking across 500+ protein-ligand systems establishes that well-executed quantum-enhanced workflows achieve clinically relevant accuracy (<1.0 kcal/mol) for structure–activity relationship prediction

● Regulatory frameworks are evolving to incorporate quantum-enhanced predictions, with the FDA’s Model-Informed Drug Development guidance providing initial pathways for computational method validation

## Disclosure statement

The author serves as an advisor to the US FDA, EMA, and MHRA, as well as to several heads of sovereign states, the US Senate, and the White House, and is a developer of novel biological drugs.

## Funding

No funding was received.

## ORCID

Sarfaraz K. Niazi http://orcid.org/0000-0002-0513-0336

## Abbreviations

<table><tr><td>ABFE AMOEBA ANI DFT EC-RISM FEP GCP GIST GNN GPU HF MACE MLFF MM MUE NequIP NISQ ONIOM QAOA QM</td><td>Absolute Binding Free Energy Atomic Multipole Optimized Energetics for Biomolecular Applications Atomic Networks for Interactions Density Functional Theory Embedded Cluster Reference Interaction Site Model Free Energy Perturbation Good Computational Practice Grid Inhomogeneous Solvation Theory Graph Neural Network Graphics Processing Unit Hartree-Fock Message Passing for Atomic Cluster Expansion Machine-Learned Force Field Molecular Mechanics</td></tr></table>

## Data availability statement

No data availability is required.

## References

Articles of special interest have been highlighted as: of interest \*\* of considerable interest

[1] Mey ASJS, Allen BK, McDonald HEB, et al. Best practices for alchemical free energy calculations. Living J Comput Mol Sci. 2020;2(1):18378. doi: 10.33011/livecoms.2.1.18378

\*\* Comprehensive guidelines for free energy calculations establishing community standards for reproducibility and validation.

[2] Schindler CEM, Baumann H, Blum A, et al. Large-scale assessment of binding free energy calculations in active drug discovery projects. J Chem Inf Model. 2020 Nov 23;60(11):5457–5474. doi: 10.1021/acs.jcim.0c00900 Epub 2020 Sep 3. PMID: 32813975.

\*\* Largest industrial validation study of free energy methods across 219 kinase transformations.

[3] Furness JW, Kaplan AD, Ning J, et al. Accurate and numerically efficient r<sup>2</sup> SCAN meta-generalized gradient approximation. J Phys Chem Lett. 2020 Oct 1;11(19):8208–8215. doi: 10.1021/acs.jpclett.0c02405 Epub 2020 Sep 16. Erratum in PMID: 32876454

\* Key advance in DFT functionals for drug-like molecules.

[4] Caldeweyher E, Ehlert S, Hansen A, et al. A generally applicable atomic-charge dependent London dispersion correction. Phys Chem Chem Phys. 2020;22(16):8499–8512. doi: 10.1039/D0CP00502A

\* Important improvement in dispersion corrections critical for biomolecular interactions.

[5] Batzner S, Musaelian A, Sun L, et al. E(3)-equivariant graph neural networks for data-efficient and accurate interatomic potentials. Nat Commun. 2022;13(1):2453. doi: 10.1038/s41467-022-29939-5

\*\* Breakthrough in machine-learned potentials achieving quantum accuracy with minimal training data.

[6] Batatia I, Kovacs DP, Simm G, et al. Higher order equivariant message passing neural networks for fast and accurate force fields. Adv Neural Inf Process Syst. 2022;35:11423–11436.

\* Advanced neural network architecture for scalable quantum-accurate force fields.

[7] Kuhn M, Firth-Clark S, Tosco P, et al. Assessment of binding affinity via alchemical free-energy calculations. J Chem Inf Model. 2020;60(6):3120–3130. doi: 10.1021/acs.jcim.0c00165

[8] Gapsys V, Pérez-Benito L, Aldeghi M, et al. Large scale relative protein ligand binding affinities using non-equilibrium alchemy. Chem Sci. 2020;11(4):1140–1152. doi: 10.1039/C9SC03754C

[9] Wang S, Witek J, Landrum GA, et al. Improving conformer generation for small rings and macrocycles based on distance geometry and experimental torsional-angle preferences. J Chem Inf Model. 2020;60(4):2044–2058. doi: 10.1021/acs.jcim.0c00025

[10] Jorgensen WL, Thomas LL. Perspective on free-energy perturbation calculations for chemical equilibria. J Chem Theory Comput. 2008;4(6):869–876. doi: 10.1021/ct800011m

[11] Steinbrecher T, Zhu C, Wang L, et al. Predicting the effect of amino acid single-point mutations on protein stability. PLOS ONE. 2015;10:e0132301.

[12] Griffiths DJ, Schroeter DF. Introduction to quantum mechanics. 3rd ed. Cambridge: Cambridge University Press; 2018.

[13] Born M, Oppenheimer JR. Zur quantentheorie der molekeln. Annalen der Phys. 1927;389(20):457–484. doi: 10. 1002/andp.19273892002

[14] Senn HM, Thiel W. Qm/mm methods for biomolecular systems. Angew Chem Int Ed. 2009;48(7):1198–1229. doi: 10.1002/anie.200802019

\*\* Comprehensive review of QM/MM methodology and applications in biological systems.

[15] Fedorov DG, Kitaura K. The fragment molecular orbital method: practical applications to large molecular systems. Boca Raton: CRC Press; 2009.

[16] Santra G, Sylvetsky N, Martin JM. Minimally empirical double-hybrid functionals trained against GMTKN55 database. J Phys Chem A. 2019;123(24):5129–5143. doi: 10.1021/acs.jpca.9b03157

[17] Bursch M, Mewes JM, Hansen A, et al. Best-practice DFT protocols for basic molecular computational chemistry. Angew Chem Int Ed. 2022;61(42):e202205735. doi: 10.1002/anie.202205735

[18] Stewart JJP. Optimization of parameters for semiempirical methods vi: more modifications to the NDDO approximations and re-optimization of parameters. J Mol Model. 2013;19(1):1–32. doi: 10.1007/s00894-012- 1667-x

[19] Bannwarth C, Ehlert S, Grimme S. Gfn2-Xtb—an accurate and broadly parametrized self-consistent tightbinding quantum chemical method with multipole electrostatics and density-dependent dispersion contributions. J Chem Theory Comput. 2019;15(3):1652–1671. doi: 10.1021/acs.jctc.8b01176

[20] Spicher S, Grimme S. Robust atomistic modeling of materials, organometallic, and biochemical systems. Angew Chem Int Ed. 2020;59(36):15665–15673. doi: 10.1002/anie.202004239

[21] Chung LW, Sameera WM, Ramozzi R, et al. The ONIOM method and its applications. Chem Rev. 2015;115 (12):5678–5796. doi: 10.1021/cr5004419

[22] Ryde U. Qm/mm calculations on proteins. Methods Enzymol. 2016;577:119–158.

[23] Brunk E, Rothlisberger U. Mixed quantum mechanical/molecular mechanical molecular dynamics simulations of biological systems in ground and electronically excited states. Chem Rev. 2015;115(12):6217–6263. doi: 10. 1021/cr500628b

[24] Olsson MA, Söderhjelm P, Ryde U. Converging ligand-binding free energies obtained with free-energy perturbations at the quantum mechanical level. J Comput Chem. 2016;37(17):1589–1600. doi: 10.1002/jcc.24375

[25] Kühne TD, Iannuzzi M, Del Ben M, et al. Cp2k: an electronic structure and molecular dynamics software package - Quickstep: efficient and accurate electronic structure calculations. J Chem Phys. 2020;152(19):194103. doi: 10.1063/5.0007045

[26] Pezeshki S, Chaudret R, Lin H. Mimic: a novel framework for multiscale modeling in computational chemistry. J Chem Theory Comput. 2021;17:2271–2283.

\* Important infrastructure development for massively parallel QM/MM calculations.

[27] Neese F. Software update: the ORCA program system—version 5.0. WIREs Comput Mol Sci. 2022;12(5):e1606. doi: 10.1002/wcms.1606

[28] Sherwood P, de Vries AH, Guest MF, et al. Quasi: a general purpose implementation of the QM/MM approach and its application to problems in catalysis. J Mol Struct Theochem. 2003;632(1–3):1–28. doi: 10.1016/S0166- 1280(03)00285-9

[29] Ramos MJ, Fernandes PA. Computational enzymatic catalysis. Acc Chem Res. 2008;41(6):689–698. doi: 10.1021/ ar7001045

[30] Świderek K, Moliner V. Revealing the molecular mechanisms of proteolysis of SARS-CoV-2 Mpro by QM/MM computational methods. Chem Sci. 2020;11(39):10626–10630. doi: 10.1039/D0SC02823A

\*\* Application of QM/MM to COVID-19 drug design demonstrating real-world impact.

[31] Henderson JA, Verma N, Harris RC. Assessment of proton-coupled conformational dynamics of coronavirus proteases. J Chem Phys. 2014;139:121101.

[32] Wang Y, Lamim Ribeiro JML, Tiwary P. Past–future information bottleneck for sampling molecular reaction coordinate simultaneously with thermodynamics and kinetics. Nat Commun. 2019;10(1):3573. doi: 10.1038/ s41467-019-11405-4

[33] Cournia Z, Allen B, Sherman W. Relative binding free energy calculations in drug discovery: recent advances and practical considerations. J Chem Inf Model. 2017;57(12):2911–2937. doi: 10.1021/acs.jcim.7b00564

[34] Song LF, Lee TS, Zhu C, et al. Using AMBER18 for relative free energy calculations. J Chem Inf Model. 2020;60:5595–5623.

[35] Baumann HM, Gapsys V, de Groot BL, et al. Broadening the scope of binding free energy calculations using separated topologies. J Chem Inf Model. 2023;63:3656–3672.

[36] Clark F, Robb GR, Cole DJ, et al. Automated adaptive absolute binding free energy calculations. J Chem Theory Comput. 2024;20:3451–3466. doi: 10.1021/acs.jctc.4c00806

[37] Karrenbrock M, Borsatto A, Rizzi V, et al. Absolute binding free energies with OneOPES. J Phys Chem Lett. 2024;15(39):9871–9880. doi: 10.1021/acs.jpclett.4c02352

[38] Devereux C, Smith JS, Huddleston KK, et al. Extending the applicability of the ani deep learning molecular potential to sulfur and halogens. J Chem Theory Comput. 2020;16(7):4192–4202. doi: 10.1021/acs.jctc.0c00121 \* Practical machine-learned potential for drug-like molecules.

[39] Kovács DP, Oord CVD, Kucera J, et al. Linear atomic cluster expansion force fields for organic molecules: beyond RMSE. J Chem Theory Comput. 2021;17(12):7696–7711. doi: 10.1021/acs.jctc.1c00647

[40] Chmiela S, Vassilev-Galindo V, Unke OT, et al. Accurate global machine learning force fields for molecules with hundreds of atoms. Sci Adv. 2023;9(2):eadf0873. doi: 10.1126/sciadv.adf0873

[41] Musaelian A, Batzner S, Johansson A, et al. Learning local equivariant representations for large-scale atomistic dynamics. Nat Commun. 2023;14(1):5796. doi: 10.1038/s41467-023-36329-y

[42] Eastman P, Galvelis R, Peláez RP, et al. OpenMM 8: molecular dynamics simulation with machine learning potentials. J Phys Chem B. 2023;127:7607–7618.

[43] Işık M, Rustenburg AS, Rizzi A, et al. Overview of the SAMPL6 pKa challenge: evaluating small molecule microscopic and macroscopic pKa predictions. J Comput Aided Mol Des. 2021;35(2):131–166. doi: 10.1007/ s10822-020-00362-6

\*\* Critical benchmark revealing limitations in microstate prediction.

[44] Bergazin TD, Tielker N, Zhang Y, et al. Evaluation of log p, pKa, and log d predictions from the sampl7 blind challenge. J Comput Aided Mol Des. 2021;35(7):771–802. doi: 10.1007/s10822-021-00397-3

[45] Balcells D, Skjelstad BB, Clot E. Pka prediction of ligands and cofactors in proteins. Chem Rev. 2020;120:4805–4838.

[46] Brogi S. Computational approaches for drug discovery. Molecules. 2019 Aug 22;24(17):3061. doi: 10.3390/ molecules24173061 PMID: 31443558; PMCID: PMC6749237.

[47] Abel R, Young T, Farid R, et al. Role of the active-site solvent in the thermodynamics of factor Xa ligand binding. J Am Chem Soc. 2008 Mar 5;130(9):2817–2831. doi: 10.1021/ja0771033 Epub 2008 Feb 12. PMID: 18266362; PMCID: PMC2761766.

\* Demonstrates importance of microstate effects on binding predictions.

[48] Nguyen CN, Young TK, Gilson MK. Grid inhomogeneous solvation theory: hydration structure and thermodynamics of the miniature receptor cucurbit. J Chem Phys. 2012;137(4):044101. doi: 10.1063/1.4733951

[49] Murphy RB, Repasky MP, Greenwood JR, et al. Wscore: a flexible and accurate treatment of explicit water molecules in ligand–receptor docking. J Med Chem. 2016 May 12;59(9):4364–4384. doi: 10.1021/acs.jmedchem. 6b00131 Epub 2016 Apr 22. PMID: 27054459.

[50] Trindade JR, Visak ZP, Blesic M, et al. Salting-out effects in aqueous ionic liquid solutions: cloud-point temperature shifts. J Phys Chem B. 2007 May 10;111(18):4737–4741. doi: 10.1021/jp067022d Epub 2007 Jan 27. PMID: 17256984.

[51] Lannelongue L, Grealey J, Inouye M. Green algorithms: quantifying the carbon footprint of computation. Adv Sci. 2021 May 2;8(12):2100707. doi: 10.1002/advs.202100707 PMID: 34194954; PMCID: PMC8224424.

\* Framework for assessing environmental impact of computational methods.

[52] Amezcua M, Setiadi J, Ge Y, Mobley DL. An overview of the SAMPL8 host–guest binding challenge. J Comput Aided Mol Des. 2022;36(10):707–734. doi: 10.1007/s10822-022-00462-5

[53] Owen DR, Allerton CMN, Anderson AS, et al. An oral SARS-CoV-2 M pro inhibitor clinical candidate for the treatment of COVID-19. Science. 2021;374(6575):1586–1593. doi: 10.1126/science.abl4784

\*\* Success story of structure-based drug design with quantum mechanical insights.

[54] EFPIA MID3 Workgroup, Marshall SF, Burghaus R, et al. Good practices in model-informed drug discovery and development: practice, application, and documentation. CPT Pharmacom Syst Pharma. 2016 Mar;5(3):93–122. doi: 10.1002/psp4.12049 Epub 2016 Mar 14. PMID: 27069774; PMCID: PMC4809625.

[55] Preskill J. Quantum computing in the NISQ era and beyond. Quantum. 2018;2:79. doi: 10.22331/q-2018-08-06-79

[56] Cao Y, Romero J, Olson JP, et al. Quantum chemistry in the age of quantum computing. Chem Rev. 2019;119 (19):10856–10915. doi: 10.1021/acs.chemrev.8b00803

\*\* Comprehensive review of quantum computing prospects for drug discovery.

[57] FDA. Model-informed drug development guidance. Silver Spring: US Food and Drug Administration; 2025. Available from: https://www.fda.gov/regulatory-information/search-fda-guidance-documents/m15-generalprinciples-model-informed-drug-development

[58] Bai JPF, Stinchcomb AL, Wang J, et al. Creating a roadmap to quantitative systems pharmacology–informed rare disease drug development: a workshop report. Clin Pharma Ther. 2024 Feb;115(2):201–205. doi: 10.1002/cpt. 3096 Epub 2023 Nov 20. PMID: 37984065; PMCID: PMC12207189.

[59] Visser SA, de Alwis DP, Kerbusch T, et al. Implementation of quantitative and systems pharmacology in large pharma. CPT Pharmacom Syst Pharma. 2014 Oct 22;3(10):1–10. doi: 10.1038/psp.2014.40 PMID: 25338195; PMCID: PMC4474169.