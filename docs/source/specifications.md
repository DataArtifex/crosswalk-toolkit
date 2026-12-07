# Supported Specifications

## Built-in Specifications

### DDI-Codebook (`ddi-c`)
- **Versions**: `1.2.2`, `2.5`, `2.6` (default `2.6`)
- **Direction**: Read / Write (`DdiCodebookReader`, `DdiCodebookWriter`)
- **Extra**: `dartfx-crosswalk[ddi]`
- **Highlights**: Supports single- and multi-file studies, multilingual text, `<concept vocabURI="...">`, code lists with missing-value flags and category frequencies, summary statistics, bounding boxes, funding agencies, data collectors, cleaning operations, and external resources (`otherMat`).

### DDI-Lifecycle (`ddi-l`) & DDI-CDI (`ddi-cdi`)
- **Versions**: `ddi-l` (`3.3`, `4.0` — default `4.0`), `ddi-cdi` (`1.0`)
- **Direction**:
  - **Read (`ddi-l`)**: `DdiLifecycleReader` reads DDI-L 3.3 and 4.0 XML or `ddilifecycle` (`model` / `model_3_3`) objects into `FairMetadataIR` for conversion to any target spec.
  - **Direct bridges**: `DdiLifecycleVersionBridge` (`ddi-l@3.3 <-> ddi-l@4.0` with `validate_ddi33_compatibility` warnings), `DdiCodebookToLifecycleBridge`, `DdiCodebookToCdiBridge`, `FairSchemaToDdiLifecycleBridge`, and `FairSchemaToDdiCdiBridge`.
- **Extra**: `dartfx-crosswalk[ddi]` (and `dartfx-crosswalk[fairschema,ddi]` for FAIRSchema bridges).

### W3C DCAT-3 (`dcat`)
- **Versions**: `3.0`
- **Profiles**: `ap-hvd` (DCAT-AP High-Value Datasets — default), `ap` (DCAT-AP), `us` (DCAT-US 3.0), `w3c`
- **Direction**: Read / Write (`DcatReader`, `DcatWriter`)
- **Extra**: `dartfx-crosswalk[dcat]`
- **Highlights**: Reads and writes `rdflib.Graph` (Turtle / JSON-LD), including `dcat:contactPoint`, `dcterms:bibliographicCitation`, `foaf:page`, temporal/spatial coverage, and EU HVD properties (`applicableLegislation`, `hvdCategory`). Supports `dataset_uri` in `DcatReader` to select a specific dataset from a multi-dataset catalog graph, and exports `DdiCodebookDcatConverter` and `codebook_to_dcat_graph` publicly.

### CDIF 2.0 (`cdif`)
- **Versions**: `2.0`
- **Profiles**: `discovery`, `data_description`, `complete` (supports composite profiles such as `cdif@2.0:discovery,data_description`)
- **Direction**: Read / Write (`CdifReader`, `CdifWriter`)
- **Extra**: `dartfx-crosswalk[cdif]`
- **Highlights**: Outputs CDIF Pydantic models by default or serialized RDF/JSON-LD strings when `format` is set (`"json-ld"`, `"turtle"`, etc.). Also exports `DdiCodebookCdifConverter` publicly.

### MLCommons Croissant (`croissant`)
- **Versions**: `1.0`, `1.1` (default `1.1`)
- **Direction**: Read / Write (`CroissantReader`, `CroissantWriter`)
- **Extra**: `dartfx-crosswalk[croissant]`
- **Highlights**:
  - **Croissant 1.0**: `FileObject` + `RecordSet` per file, water-filling variable budgeting (`max_variables`), and code-list `RecordSet`s (`include_codes`, `max_codes`).
  - **Croissant 1.1**: Adds `conformsTo: http://mlcommons.org/croissant/1.1`, `isEnumeration` on code-list record sets, `equivalentProperty` semantic concept URIs, field summary statistics (`cr:statistics`), multilingual `@language` maps, `isArray`, `rai:dataCollection`, `rai:dataCollectionType`, `rai:dataCollectionTimeFrame`, `rai:dataUseCases`, and `rai:dataPreprocessingProtocol`.

### FAIR Data JSON Schema (`fairschema`)
- **Versions**: `1.0`
- **Direction**: Read / Write (`FairSchemaReader`, `FairSchemaWriter`)
- **Extra**: `dartfx-crosswalk[fairschema]`
- **Writer options**:
  - `as_dict=True`: Return a plain JSON-Schema dict instead of a `DatasetSchema` model.
  - `file_id="F2"`: Filter output properties to a single file in multi-file datasets. When writing all files together, colliding variable names across files are automatically disambiguated (`{file_id}_{name}`).

## External Plugins

### Socrata SODA / View API (`socrata`)
- **Provided by**: `dartfx-socrata` (`socrata-toolkit`) via Python entry points
- **Versions**: `2.1`
- **Direction**: Read (`SocrataCrosswalkReader`)
- **Highlights**: Extracts Socrata view metadata, SKOS custom-field FAIR metadata, and column `cachedContents` statistics and top categories.
