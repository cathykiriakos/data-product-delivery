"""
NiData BI Parser Utility
Specialized tool for parsing Tableau and Power BI metadata schemas.

This module provides:
- Tableau workbook (.twb/.twbx) parsing for calculated fields and LOD expressions
- Power BI (.pbix) parsing for DAX measures and calculated columns
- Source-to-visualization mapping extraction
- Business logic extraction and normalization
- Integration with the Agent Knowledge Graph

Used by the Requirements Analyzer to ingest BI metadata early in the workflow.
"""

import re
import json
import logging
import xml.etree.ElementTree as ET
from typing import Dict, List, Optional, Any, Tuple, Set
from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum
import zipfile
import io
import os

logger = logging.getLogger(__name__)


class BIPlatform(str, Enum):
    """Supported BI platforms."""
    TABLEAU = "TABLEAU"
    POWER_BI = "POWER_BI"
    LOOKER = "LOOKER"


class CalculationType(str, Enum):
    """Types of calculated fields."""
    LOD_EXPRESSION = "LOD_EXPRESSION"  # Tableau Level of Detail
    TABLE_CALC = "TABLE_CALC"  # Tableau Table Calculation
    DAX_MEASURE = "DAX_MEASURE"  # Power BI DAX Measure
    DAX_CALCULATED_COLUMN = "DAX_CALCULATED_COLUMN"  # Power BI DAX Column
    AGGREGATE = "AGGREGATE"  # Standard aggregation
    SIMPLE = "SIMPLE"  # Basic calculation
    LOOKML = "LOOKML"  # Looker LookML dimension/measure


class DataTypeMapping(str, Enum):
    """Standard data type mappings."""
    STRING = "STRING"
    INTEGER = "INTEGER"
    DECIMAL = "DECIMAL"
    DATE = "DATE"
    DATETIME = "DATETIME"
    BOOLEAN = "BOOLEAN"
    UNKNOWN = "UNKNOWN"


@dataclass
class BICalculatedField:
    """Represents a calculated field from a BI tool."""
    field_id: str
    field_name: str
    field_caption: str
    calculation_type: CalculationType
    formula: str
    data_type: DataTypeMapping
    referenced_fields: List[str] = field(default_factory=list)
    referenced_tables: List[str] = field(default_factory=list)
    lod_level: Optional[str] = None  # FIXED, INCLUDE, EXCLUDE for Tableau
    aggregation: Optional[str] = None
    description: Optional[str] = None
    source_platform: BIPlatform = BIPlatform.TABLEAU
    raw_metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict:
        return {
            **asdict(self),
            'calculation_type': self.calculation_type.value,
            'data_type': self.data_type.value,
            'source_platform': self.source_platform.value
        }


@dataclass
class BIDatasource:
    """Represents a datasource connection from a BI tool."""
    datasource_id: str
    datasource_name: str
    connection_type: str
    database_server: Optional[str] = None
    database_name: Optional[str] = None
    schema_name: Optional[str] = None
    tables: List[Dict[str, Any]] = field(default_factory=list)
    columns: List[Dict[str, Any]] = field(default_factory=list)
    calculated_fields: List[BICalculatedField] = field(default_factory=list)
    source_platform: BIPlatform = BIPlatform.TABLEAU
    raw_metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict:
        return {
            'datasource_id': self.datasource_id,
            'datasource_name': self.datasource_name,
            'connection_type': self.connection_type,
            'database_server': self.database_server,
            'database_name': self.database_name,
            'schema_name': self.schema_name,
            'tables': self.tables,
            'columns': self.columns,
            'calculated_fields': [cf.to_dict() for cf in self.calculated_fields],
            'source_platform': self.source_platform.value,
            'raw_metadata': self.raw_metadata
        }


@dataclass
class BIVisualization:
    """Represents a visualization/sheet from a BI tool."""
    viz_id: str
    viz_name: str
    viz_type: str
    datasource_ids: List[str] = field(default_factory=list)
    fields_used: List[str] = field(default_factory=list)
    filters: List[Dict[str, Any]] = field(default_factory=list)
    aggregations: List[Dict[str, Any]] = field(default_factory=list)
    source_platform: BIPlatform = BIPlatform.TABLEAU

    def to_dict(self) -> Dict:
        return {
            **asdict(self),
            'source_platform': self.source_platform.value
        }


@dataclass
class BIWorkbook:
    """Represents a complete BI workbook/report."""
    workbook_id: str
    workbook_name: str
    source_platform: BIPlatform
    datasources: List[BIDatasource] = field(default_factory=list)
    visualizations: List[BIVisualization] = field(default_factory=list)
    parameters: List[Dict[str, Any]] = field(default_factory=list)
    created_date: Optional[datetime] = None
    modified_date: Optional[datetime] = None
    author: Optional[str] = None
    raw_metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict:
        return {
            'workbook_id': self.workbook_id,
            'workbook_name': self.workbook_name,
            'source_platform': self.source_platform.value,
            'datasources': [ds.to_dict() for ds in self.datasources],
            'visualizations': [viz.to_dict() for viz in self.visualizations],
            'parameters': self.parameters,
            'created_date': self.created_date.isoformat() if self.created_date else None,
            'modified_date': self.modified_date.isoformat() if self.modified_date else None,
            'author': self.author,
            'raw_metadata': self.raw_metadata
        }


@dataclass
class SourceToVizMapping:
    """Maps source data to visualization fields."""
    mapping_id: str
    source_table: str
    source_column: str
    target_field: str
    transformation_type: str
    transformation_logic: Optional[str] = None
    aggregation: Optional[str] = None
    filter_condition: Optional[str] = None
    viz_name: Optional[str] = None
    datasource_name: Optional[str] = None

    def to_dict(self) -> Dict:
        return asdict(self)


class BIParserUtility:
    """
    Main utility class for parsing BI tool metadata.

    Supports:
    - Tableau workbooks (.twb, .twbx)
    - Tableau data sources (.tds, .tdsx)
    - Power BI reports (.pbix) - via extracted metadata
    - Power BI datasets (XMLA/API metadata)
    """

    def __init__(self, config: Optional[Dict] = None):
        """
        Initialize the BI Parser Utility.

        Args:
            config: Optional configuration dictionary
        """
        self.config = config or {}
        self.logger = logging.getLogger(f"{__name__}.BIParserUtility")

        # LOD expression pattern for Tableau
        self.lod_pattern = re.compile(
            r'\{(FIXED|INCLUDE|EXCLUDE)\s+\[([^\]]+)\]\s*:\s*(.+?)\}',
            re.IGNORECASE | re.DOTALL
        )

        # DAX measure pattern for Power BI
        self.dax_measure_pattern = re.compile(
            r'(\w+)\s*=\s*(CALCULATE|SUMX|AVERAGEX|FILTER|ALL|ALLEXCEPT|RELATED|RELATEDTABLE|VALUES|DISTINCT|SUMMARIZE|ADDCOLUMNS).*',
            re.IGNORECASE | re.DOTALL
        )

        # Field reference patterns
        self.tableau_field_ref_pattern = re.compile(r'\[([^\]]+)\]')
        self.dax_field_ref_pattern = re.compile(r"'([^']+)'\[([^\]]+)\]|\[([^\]]+)\]")

    # -------------------------------------------------------------------------
    # TABLEAU PARSING
    # -------------------------------------------------------------------------

    def parse_tableau_workbook(self, file_path: str) -> BIWorkbook:
        """
        Parse a Tableau workbook file.

        Args:
            file_path: Path to .twb or .twbx file

        Returns:
            BIWorkbook object with parsed metadata
        """
        self.logger.info(f"Parsing Tableau workbook: {file_path}")

        # Determine file type
        if file_path.endswith('.twbx'):
            xml_content = self._extract_twbx(file_path)
        elif file_path.endswith('.twb'):
            with open(file_path, 'r', encoding='utf-8') as f:
                xml_content = f.read()
        else:
            raise ValueError(f"Unsupported file type: {file_path}")

        # Parse XML
        root = ET.fromstring(xml_content)

        # Extract workbook metadata
        workbook_name = os.path.basename(file_path).replace('.twbx', '').replace('.twb', '')

        workbook = BIWorkbook(
            workbook_id=f"TBL_{workbook_name}_{datetime.now().strftime('%Y%m%d%H%M%S')}",
            workbook_name=workbook_name,
            source_platform=BIPlatform.TABLEAU
        )

        # Parse datasources
        workbook.datasources = self._parse_tableau_datasources(root)

        # Parse worksheets/visualizations
        workbook.visualizations = self._parse_tableau_worksheets(root)

        # Parse parameters
        workbook.parameters = self._parse_tableau_parameters(root)

        self.logger.info(f"Parsed {len(workbook.datasources)} datasources, "
                        f"{len(workbook.visualizations)} visualizations")

        return workbook

    def _extract_twbx(self, file_path: str) -> str:
        """Extract .twb XML from .twbx package."""
        with zipfile.ZipFile(file_path, 'r') as zf:
            # Find the .twb file inside
            for name in zf.namelist():
                if name.endswith('.twb'):
                    with zf.open(name) as f:
                        return f.read().decode('utf-8')
        raise ValueError("No .twb file found in .twbx package")

    def _parse_tableau_datasources(self, root: ET.Element) -> List[BIDatasource]:
        """Parse datasource elements from Tableau XML."""
        datasources = []

        for ds_elem in root.findall('.//datasource'):
            ds_name = ds_elem.get('name', ds_elem.get('caption', 'Unknown'))

            # Skip Parameters datasource
            if ds_name == 'Parameters':
                continue

            datasource = BIDatasource(
                datasource_id=f"DS_{ds_name}",
                datasource_name=ds_name,
                connection_type="unknown",
                source_platform=BIPlatform.TABLEAU
            )

            # Parse connection details
            connection = ds_elem.find('.//connection')
            if connection is not None:
                datasource.connection_type = connection.get('class', 'unknown')
                datasource.database_server = connection.get('server')
                datasource.database_name = connection.get('dbname')
                datasource.schema_name = connection.get('schema')

            # Parse tables
            for relation in ds_elem.findall('.//relation'):
                if relation.get('type') == 'table':
                    table_name = relation.get('table')
                    if table_name:
                        # Clean up Tableau table name format [schema].[table]
                        clean_name = table_name.strip('[]').replace('][', '.')
                        datasource.tables.append({
                            'table_name': clean_name,
                            'connection': relation.get('connection')
                        })

            # Parse columns
            for column in ds_elem.findall('.//column'):
                col_name = column.get('name', '').strip('[]')
                col_data = {
                    'column_name': col_name,
                    'caption': column.get('caption', col_name),
                    'datatype': column.get('datatype'),
                    'role': column.get('role'),
                    'type': column.get('type'),
                    'hidden': column.get('hidden', 'false') == 'true'
                }
                datasource.columns.append(col_data)

            # Parse calculated fields
            datasource.calculated_fields = self._parse_tableau_calculations(ds_elem)

            datasources.append(datasource)

        return datasources

    def _parse_tableau_calculations(self, ds_elem: ET.Element) -> List[BICalculatedField]:
        """Parse calculated fields from a Tableau datasource."""
        calculations = []

        for column in ds_elem.findall('.//column'):
            calc_elem = column.find('.//calculation')
            if calc_elem is not None:
                formula = calc_elem.get('formula', '')
                if not formula:
                    continue

                field_name = column.get('name', '').strip('[]')
                caption = column.get('caption', field_name)

                # Determine calculation type
                calc_type = self._classify_tableau_calculation(formula)

                # Extract LOD level if applicable
                lod_level = None
                lod_match = self.lod_pattern.search(formula)
                if lod_match:
                    lod_level = lod_match.group(1).upper()

                # Extract referenced fields
                ref_fields = self.tableau_field_ref_pattern.findall(formula)

                # Determine data type
                datatype = column.get('datatype', 'unknown')
                mapped_type = self._map_tableau_datatype(datatype)

                calc_field = BICalculatedField(
                    field_id=f"CALC_{field_name}",
                    field_name=field_name,
                    field_caption=caption,
                    calculation_type=calc_type,
                    formula=formula,
                    data_type=mapped_type,
                    referenced_fields=ref_fields,
                    lod_level=lod_level,
                    aggregation=self._extract_tableau_aggregation(formula),
                    source_platform=BIPlatform.TABLEAU,
                    raw_metadata={'datatype': datatype, 'role': column.get('role')}
                )
                calculations.append(calc_field)

        return calculations

    def _classify_tableau_calculation(self, formula: str) -> CalculationType:
        """Classify the type of Tableau calculation."""
        formula_upper = formula.upper()

        # Check for LOD expressions
        if any(kw in formula_upper for kw in ['{FIXED', '{INCLUDE', '{EXCLUDE']):
            return CalculationType.LOD_EXPRESSION

        # Check for table calculations
        table_calc_functions = [
            'RUNNING_', 'WINDOW_', 'RANK', 'INDEX', 'FIRST', 'LAST',
            'LOOKUP', 'PREVIOUS_VALUE', 'SIZE', 'TOTAL'
        ]
        if any(func in formula_upper for func in table_calc_functions):
            return CalculationType.TABLE_CALC

        # Check for aggregations
        agg_functions = ['SUM(', 'AVG(', 'MIN(', 'MAX(', 'COUNT(', 'COUNTD(', 'MEDIAN(', 'ATTR(']
        if any(func in formula_upper for func in agg_functions):
            return CalculationType.AGGREGATE

        return CalculationType.SIMPLE

    def _map_tableau_datatype(self, datatype: str) -> DataTypeMapping:
        """Map Tableau data types to standard types."""
        datatype = (datatype or '').lower()

        mapping = {
            'string': DataTypeMapping.STRING,
            'integer': DataTypeMapping.INTEGER,
            'real': DataTypeMapping.DECIMAL,
            'date': DataTypeMapping.DATE,
            'datetime': DataTypeMapping.DATETIME,
            'boolean': DataTypeMapping.BOOLEAN
        }

        return mapping.get(datatype, DataTypeMapping.UNKNOWN)

    def _extract_tableau_aggregation(self, formula: str) -> Optional[str]:
        """Extract the primary aggregation function from a formula."""
        agg_pattern = re.compile(r'(SUM|AVG|MIN|MAX|COUNT|COUNTD|MEDIAN|ATTR)\s*\(', re.IGNORECASE)
        match = agg_pattern.search(formula)
        return match.group(1).upper() if match else None

    def _parse_tableau_worksheets(self, root: ET.Element) -> List[BIVisualization]:
        """Parse worksheet/visualization elements from Tableau XML."""
        visualizations = []

        for ws_elem in root.findall('.//worksheet'):
            ws_name = ws_elem.get('name', 'Unknown')

            viz = BIVisualization(
                viz_id=f"VIZ_{ws_name}",
                viz_name=ws_name,
                viz_type=self._determine_viz_type(ws_elem),
                source_platform=BIPlatform.TABLEAU
            )

            # Extract datasources used
            for ds_dep in ws_elem.findall('.//datasource-dependencies'):
                ds_name = ds_dep.get('datasource')
                if ds_name and ds_name not in viz.datasource_ids:
                    viz.datasource_ids.append(ds_name)

            # Extract fields used
            for col_inst in ws_elem.findall('.//column-instance'):
                col_name = col_inst.get('column', '').strip('[]')
                if col_name and col_name not in viz.fields_used:
                    viz.fields_used.append(col_name)

            # Extract filters
            for filter_elem in ws_elem.findall('.//filter'):
                filter_data = {
                    'column': filter_elem.get('column', '').strip('[]'),
                    'class': filter_elem.get('class')
                }
                viz.filters.append(filter_data)

            visualizations.append(viz)

        return visualizations

    def _determine_viz_type(self, ws_elem: ET.Element) -> str:
        """Determine the visualization type from worksheet element."""
        # Look for mark type
        mark_elem = ws_elem.find('.//mark')
        if mark_elem is not None:
            mark_class = mark_elem.get('class', '')
            mark_mapping = {
                'Bar': 'bar_chart',
                'Line': 'line_chart',
                'Area': 'area_chart',
                'Circle': 'scatter_plot',
                'Square': 'heatmap',
                'Pie': 'pie_chart',
                'Map': 'map',
                'Text': 'text_table',
                'Shape': 'shape_chart',
                'Gantt': 'gantt_chart'
            }
            return mark_mapping.get(mark_class, 'unknown')
        return 'unknown'

    def _parse_tableau_parameters(self, root: ET.Element) -> List[Dict[str, Any]]:
        """Parse parameters from Tableau XML."""
        parameters = []

        for param_ds in root.findall('.//datasource[@name="Parameters"]'):
            for column in param_ds.findall('.//column'):
                param = {
                    'name': column.get('name', '').strip('[]'),
                    'caption': column.get('caption'),
                    'datatype': column.get('datatype'),
                    'value': column.get('value')
                }
                parameters.append(param)

        return parameters

    # -------------------------------------------------------------------------
    # POWER BI PARSING
    # -------------------------------------------------------------------------

    def parse_powerbi_metadata(self, metadata: Dict[str, Any]) -> BIWorkbook:
        """
        Parse Power BI metadata from API response or extracted JSON.

        Args:
            metadata: Dictionary containing Power BI metadata

        Returns:
            BIWorkbook object with parsed metadata
        """
        self.logger.info("Parsing Power BI metadata")

        workbook = BIWorkbook(
            workbook_id=metadata.get('id', f"PBI_{datetime.now().strftime('%Y%m%d%H%M%S')}"),
            workbook_name=metadata.get('name', 'Unknown'),
            source_platform=BIPlatform.POWER_BI,
            author=metadata.get('createdBy'),
            raw_metadata=metadata
        )

        # Parse datasets/datasources
        for dataset in metadata.get('datasets', []):
            datasource = self._parse_powerbi_dataset(dataset)
            workbook.datasources.append(datasource)

        # Parse reports/visualizations
        for report in metadata.get('reports', []):
            for page in report.get('pages', []):
                for visual in page.get('visuals', []):
                    viz = self._parse_powerbi_visual(visual, page.get('name', 'Unknown'))
                    workbook.visualizations.append(viz)

        return workbook

    def _parse_powerbi_dataset(self, dataset: Dict[str, Any]) -> BIDatasource:
        """Parse a Power BI dataset into a BIDatasource."""
        datasource = BIDatasource(
            datasource_id=dataset.get('id', f"DS_{dataset.get('name', 'Unknown')}"),
            datasource_name=dataset.get('name', 'Unknown'),
            connection_type='powerbi_dataset',
            source_platform=BIPlatform.POWER_BI,
            raw_metadata=dataset
        )

        # Parse tables
        for table in dataset.get('tables', []):
            table_data = {
                'table_name': table.get('name'),
                'is_hidden': table.get('isHidden', False)
            }
            datasource.tables.append(table_data)

            # Parse columns
            for column in table.get('columns', []):
                col_data = {
                    'table_name': table.get('name'),
                    'column_name': column.get('name'),
                    'datatype': column.get('dataType'),
                    'is_hidden': column.get('isHidden', False)
                }
                datasource.columns.append(col_data)

            # Parse measures (DAX)
            for measure in table.get('measures', []):
                calc_field = self._parse_dax_measure(measure, table.get('name'))
                datasource.calculated_fields.append(calc_field)

        return datasource

    def _parse_dax_measure(self, measure: Dict[str, Any], table_name: str) -> BICalculatedField:
        """Parse a DAX measure into a BICalculatedField."""
        formula = measure.get('expression', '')

        # Extract referenced fields from DAX
        ref_fields = []
        ref_tables = set()

        for match in self.dax_field_ref_pattern.finditer(formula):
            if match.group(1):  # 'Table'[Column] format
                ref_tables.add(match.group(1))
                ref_fields.append(f"{match.group(1)}[{match.group(2)}]")
            elif match.group(3):  # [Column] format
                ref_fields.append(match.group(3))

        return BICalculatedField(
            field_id=f"DAX_{table_name}_{measure.get('name', 'Unknown')}",
            field_name=measure.get('name', 'Unknown'),
            field_caption=measure.get('displayFolder', measure.get('name', 'Unknown')),
            calculation_type=CalculationType.DAX_MEASURE,
            formula=formula,
            data_type=self._map_powerbi_datatype(measure.get('dataType')),
            referenced_fields=ref_fields,
            referenced_tables=list(ref_tables),
            description=measure.get('description'),
            source_platform=BIPlatform.POWER_BI,
            raw_metadata=measure
        )

    def _parse_powerbi_visual(self, visual: Dict[str, Any], page_name: str) -> BIVisualization:
        """Parse a Power BI visual into a BIVisualization."""
        return BIVisualization(
            viz_id=visual.get('name', f"VIZ_{page_name}"),
            viz_name=visual.get('title', visual.get('name', 'Unknown')),
            viz_type=visual.get('type', 'unknown'),
            fields_used=visual.get('fields', []),
            filters=visual.get('filters', []),
            source_platform=BIPlatform.POWER_BI
        )

    def _map_powerbi_datatype(self, datatype: str) -> DataTypeMapping:
        """Map Power BI data types to standard types."""
        datatype = (datatype or '').lower()

        mapping = {
            'string': DataTypeMapping.STRING,
            'text': DataTypeMapping.STRING,
            'int64': DataTypeMapping.INTEGER,
            'double': DataTypeMapping.DECIMAL,
            'decimal': DataTypeMapping.DECIMAL,
            'datetime': DataTypeMapping.DATETIME,
            'date': DataTypeMapping.DATE,
            'boolean': DataTypeMapping.BOOLEAN,
            'binary': DataTypeMapping.UNKNOWN
        }

        return mapping.get(datatype, DataTypeMapping.UNKNOWN)

    # -------------------------------------------------------------------------
    # SOURCE-TO-VIZ MAPPING
    # -------------------------------------------------------------------------

    def extract_source_to_viz_mappings(self, workbook: BIWorkbook) -> List[SourceToVizMapping]:
        """
        Extract source-to-visualization mappings from a parsed workbook.

        Args:
            workbook: Parsed BIWorkbook object

        Returns:
            List of SourceToVizMapping objects
        """
        mappings = []
        mapping_counter = 0

        for viz in workbook.visualizations:
            for ds_id in viz.datasource_ids:
                # Find the datasource
                datasource = next(
                    (ds for ds in workbook.datasources if ds.datasource_id == ds_id or ds.datasource_name == ds_id),
                    None
                )

                if not datasource:
                    continue

                for field_name in viz.fields_used:
                    # Check if field is a calculated field
                    calc_field = next(
                        (cf for cf in datasource.calculated_fields if cf.field_name == field_name),
                        None
                    )

                    if calc_field:
                        # Map calculated field dependencies to source
                        for ref_field in calc_field.referenced_fields:
                            # Find source column
                            source_col = next(
                                (col for col in datasource.columns if col.get('column_name') == ref_field),
                                None
                            )

                            source_table = 'unknown'
                            if source_col:
                                source_table = source_col.get('table_name', 'unknown')
                            elif datasource.tables:
                                source_table = datasource.tables[0].get('table_name', 'unknown')

                            mapping = SourceToVizMapping(
                                mapping_id=f"MAP_{mapping_counter:04d}",
                                source_table=source_table,
                                source_column=ref_field,
                                target_field=field_name,
                                transformation_type=calc_field.calculation_type.value,
                                transformation_logic=calc_field.formula,
                                aggregation=calc_field.aggregation,
                                viz_name=viz.viz_name,
                                datasource_name=datasource.datasource_name
                            )
                            mappings.append(mapping)
                            mapping_counter += 1
                    else:
                        # Direct field mapping
                        source_col = next(
                            (col for col in datasource.columns if col.get('column_name') == field_name),
                            None
                        )

                        source_table = 'unknown'
                        if source_col:
                            source_table = source_col.get('table_name', 'unknown')
                        elif datasource.tables:
                            source_table = datasource.tables[0].get('table_name', 'unknown')

                        mapping = SourceToVizMapping(
                            mapping_id=f"MAP_{mapping_counter:04d}",
                            source_table=source_table,
                            source_column=field_name,
                            target_field=field_name,
                            transformation_type='DIRECT',
                            viz_name=viz.viz_name,
                            datasource_name=datasource.datasource_name
                        )
                        mappings.append(mapping)
                        mapping_counter += 1

        return mappings

    # -------------------------------------------------------------------------
    # GOLD LAYER ALIGNMENT
    # -------------------------------------------------------------------------

    def analyze_gold_layer_alignment(
        self,
        workbook: BIWorkbook,
        gold_layer_schema: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Analyze alignment between BI calculated fields and proposed Gold Layer.

        Args:
            workbook: Parsed BIWorkbook
            gold_layer_schema: Schema definition for the Gold Layer

        Returns:
            Dictionary with alignment analysis
        """
        analysis = {
            'aligned_fields': [],
            'missing_in_gold': [],
            'redundant_calculations': [],
            'transformation_recommendations': [],
            'lod_expressions_to_materialize': []
        }

        gold_columns = set()
        for table in gold_layer_schema.get('tables', []):
            for col in table.get('columns', []):
                gold_columns.add(col.get('name', '').lower())

        for ds in workbook.datasources:
            for calc_field in ds.calculated_fields:
                field_name_lower = calc_field.field_name.lower()

                # Check if field exists in Gold Layer
                if field_name_lower in gold_columns:
                    analysis['aligned_fields'].append({
                        'field_name': calc_field.field_name,
                        'calculation_type': calc_field.calculation_type.value,
                        'formula': calc_field.formula
                    })
                else:
                    analysis['missing_in_gold'].append({
                        'field_name': calc_field.field_name,
                        'calculation_type': calc_field.calculation_type.value,
                        'formula': calc_field.formula,
                        'recommendation': self._get_materialization_recommendation(calc_field)
                    })

                # LOD expressions should be considered for materialization
                if calc_field.calculation_type == CalculationType.LOD_EXPRESSION:
                    analysis['lod_expressions_to_materialize'].append({
                        'field_name': calc_field.field_name,
                        'lod_level': calc_field.lod_level,
                        'formula': calc_field.formula,
                        'referenced_fields': calc_field.referenced_fields
                    })

        return analysis

    def _get_materialization_recommendation(self, calc_field: BICalculatedField) -> str:
        """Generate materialization recommendation for a calculated field."""
        if calc_field.calculation_type == CalculationType.LOD_EXPRESSION:
            if calc_field.lod_level == 'FIXED':
                return "Consider pre-aggregating at the FIXED dimension level in Gold Layer"
            elif calc_field.lod_level == 'INCLUDE':
                return "INCLUDE LOD can be replicated with appropriate GROUP BY in Gold Layer view"
            else:
                return "EXCLUDE LOD may require Window Functions in Gold Layer"

        elif calc_field.calculation_type == CalculationType.DAX_MEASURE:
            return "DAX measure should be replicated as a computed column or view in Gold Layer"

        elif calc_field.calculation_type == CalculationType.TABLE_CALC:
            return "Table calculation requires Window Functions or materialized aggregate table"

        elif calc_field.calculation_type == CalculationType.AGGREGATE:
            return "Simple aggregate can be pre-computed in Gold Layer aggregate table"

        return "Evaluate if calculation should be moved to Gold Layer for consistency"

    # -------------------------------------------------------------------------
    # EXPORT / INTEGRATION
    # -------------------------------------------------------------------------

    def export_to_graph_nodes(
        self,
        workbook: BIWorkbook
    ) -> Tuple[List[Dict], List[Dict]]:
        """
        Export workbook metadata as Knowledge Graph nodes and edges.

        Args:
            workbook: Parsed BIWorkbook

        Returns:
            Tuple of (nodes, edges) for the Knowledge Graph
        """
        nodes = []
        edges = []

        # Create workbook/report node
        report_node = {
            'node_id': workbook.workbook_id,
            'node_type': 'REPORT',
            'node_name': workbook.workbook_name,
            'attributes': {
                'source_platform': workbook.source_platform.value,
                'author': workbook.author,
                'datasource_count': len(workbook.datasources),
                'visualization_count': len(workbook.visualizations)
            }
        }
        nodes.append(report_node)

        # Create datasource nodes
        for ds in workbook.datasources:
            ds_node = {
                'node_id': ds.datasource_id,
                'node_type': 'BI_DATASOURCE',
                'node_name': ds.datasource_name,
                'attributes': {
                    'connection_type': ds.connection_type,
                    'database_server': ds.database_server,
                    'database_name': ds.database_name,
                    'schema_name': ds.schema_name,
                    'table_count': len(ds.tables),
                    'calculated_field_count': len(ds.calculated_fields)
                }
            }
            nodes.append(ds_node)

            # Edge: Report -> Datasource
            edges.append({
                'edge_id': f"E_{workbook.workbook_id}_{ds.datasource_id}",
                'source_node_id': workbook.workbook_id,
                'target_node_id': ds.datasource_id,
                'edge_type': 'USES_DATASOURCE'
            })

            # Create calculated field nodes
            for calc in ds.calculated_fields:
                calc_node = {
                    'node_id': calc.field_id,
                    'node_type': 'CALCULATED_FIELD',
                    'node_name': calc.field_name,
                    'attributes': {
                        'calculation_type': calc.calculation_type.value,
                        'formula': calc.formula,
                        'data_type': calc.data_type.value,
                        'lod_level': calc.lod_level,
                        'referenced_fields': calc.referenced_fields
                    }
                }
                nodes.append(calc_node)

                # Edge: Datasource -> Calculated Field
                edges.append({
                    'edge_id': f"E_{ds.datasource_id}_{calc.field_id}",
                    'source_node_id': ds.datasource_id,
                    'target_node_id': calc.field_id,
                    'edge_type': 'CONTAINS_CALCULATION'
                })

        # Create visualization nodes
        for viz in workbook.visualizations:
            viz_node = {
                'node_id': viz.viz_id,
                'node_type': 'VISUALIZATION',
                'node_name': viz.viz_name,
                'attributes': {
                    'viz_type': viz.viz_type,
                    'fields_used': viz.fields_used,
                    'filter_count': len(viz.filters)
                }
            }
            nodes.append(viz_node)

            # Edge: Report -> Visualization
            edges.append({
                'edge_id': f"E_{workbook.workbook_id}_{viz.viz_id}",
                'source_node_id': workbook.workbook_id,
                'target_node_id': viz.viz_id,
                'edge_type': 'CONTAINS_VIZ'
            })

        return nodes, edges

    def to_json(self, workbook: BIWorkbook) -> str:
        """Serialize workbook to JSON."""
        return json.dumps(workbook.to_dict(), indent=2, default=str)


# Convenience functions
def parse_bi_file(file_path: str, config: Optional[Dict] = None) -> BIWorkbook:
    """
    Parse a BI file and return structured metadata.

    Args:
        file_path: Path to BI file (.twb, .twbx, or JSON metadata)
        config: Optional configuration

    Returns:
        BIWorkbook object
    """
    parser = BIParserUtility(config)

    if file_path.endswith(('.twb', '.twbx')):
        return parser.parse_tableau_workbook(file_path)
    elif file_path.endswith('.json'):
        with open(file_path, 'r') as f:
            metadata = json.load(f)
        return parser.parse_powerbi_metadata(metadata)
    else:
        raise ValueError(f"Unsupported file type: {file_path}")


def extract_business_logic(workbook: BIWorkbook) -> List[Dict[str, Any]]:
    """
    Extract all business logic (calculated fields) from a workbook.

    Args:
        workbook: Parsed BIWorkbook

    Returns:
        List of business logic definitions
    """
    logic = []

    for ds in workbook.datasources:
        for calc in ds.calculated_fields:
            logic.append({
                'datasource': ds.datasource_name,
                'field_name': calc.field_name,
                'field_caption': calc.field_caption,
                'calculation_type': calc.calculation_type.value,
                'formula': calc.formula,
                'data_type': calc.data_type.value,
                'lod_level': calc.lod_level,
                'referenced_fields': calc.referenced_fields,
                'aggregation': calc.aggregation
            })

    return logic


# =============================================================================
# DATABASE CONNECTION DISCOVERY FUNCTIONS
# =============================================================================

def discover_from_tableau_postgres(
    host: str,
    port: int = 8060,
    database: str = "workgroup",
    username: str = "readonly",
    password: str = "",
    config: Optional[Dict] = None
) -> BIWorkbook:
    """
    Discover BI metadata directly from Tableau Server's PostgreSQL repository.

    This method provides comprehensive metadata extraction including:
    - All calculated fields with LOD expressions
    - Data connections and lineage
    - Usage statistics and refresh history
    - User ownership and permissions

    Args:
        host: Tableau Server hostname
        port: PostgreSQL port (default 8060 for Tableau)
        database: Database name (default 'workgroup')
        username: Database username (typically 'readonly')
        password: Database password
        config: Optional additional configuration

    Returns:
        BIWorkbook with discovered metadata
    """
    from bi_database_connectors import (
        BIMetadataDiscoveryService,
        create_tableau_postgres_connector
    )

    service = BIMetadataDiscoveryService(config)

    # Extract metadata from Tableau PostgreSQL
    metadata = service.discover_from_tableau_postgres(
        host=host,
        port=port,
        database=database,
        username=username,
        password=password
    )

    # Convert to BIWorkbook format
    parser = BIParserUtility(config)
    return parser._convert_repository_to_workbook(metadata, BIPlatform.TABLEAU)


def discover_from_powerbi_xmla(
    workspace_name: str,
    tenant_id: str,
    client_id: str,
    client_secret: str,
    config: Optional[Dict] = None
) -> BIWorkbook:
    """
    Discover BI metadata directly from Power BI XMLA endpoint.

    Requires Power BI Premium or Premium Per User capacity with XMLA enabled.
    Provides access to:
    - DAX measures and calculated columns
    - Table relationships
    - Data model structure

    Args:
        workspace_name: Power BI workspace name
        tenant_id: Azure AD tenant ID
        client_id: Service principal client ID
        client_secret: Service principal client secret
        config: Optional additional configuration

    Returns:
        BIWorkbook with discovered metadata
    """
    from bi_database_connectors import BIMetadataDiscoveryService

    service = BIMetadataDiscoveryService(config)

    # Extract metadata from Power BI XMLA
    metadata = service.discover_from_powerbi_xmla(
        workspace_name=workspace_name,
        tenant_id=tenant_id,
        client_id=client_id,
        client_secret=client_secret
    )

    # Convert to BIWorkbook format
    parser = BIParserUtility(config)
    return parser._convert_repository_to_workbook(metadata, BIPlatform.POWER_BI)


def discover_from_powerbi_azure_sql(
    host: str,
    database: str,
    username: str,
    password: str,
    config: Optional[Dict] = None
) -> BIWorkbook:
    """
    Discover BI metadata from Power BI Azure SQL Database.

    For organizations that maintain Power BI metadata in Azure SQL.

    Args:
        host: Azure SQL server hostname
        database: Database name
        username: Database username
        password: Database password
        config: Optional additional configuration

    Returns:
        BIWorkbook with discovered metadata
    """
    from bi_database_connectors import BIMetadataDiscoveryService

    service = BIMetadataDiscoveryService(config)

    # Extract metadata from Azure SQL
    metadata = service.discover_from_powerbi_azure_sql(
        host=host,
        database=database,
        username=username,
        password=password
    )

    # Convert to BIWorkbook format
    parser = BIParserUtility(config)
    return parser._convert_repository_to_workbook(metadata, BIPlatform.POWER_BI)


# Add method to BIParserUtility class for repository conversion
def _convert_repository_to_workbook(
    self,
    metadata: Any,
    platform: BIPlatform
) -> BIWorkbook:
    """
    Convert repository metadata to BIWorkbook format.

    Args:
        metadata: Repository metadata (TableauRepositoryMetadata or PowerBIRepositoryMetadata)
        platform: BI platform

    Returns:
        BIWorkbook object
    """
    from bi_database_connectors import (
        TableauRepositoryMetadata,
        PowerBIRepositoryMetadata
    )

    workbook = BIWorkbook(
        workbook_id=f"{platform.value}_REPO_{datetime.now().strftime('%Y%m%d%H%M%S')}",
        workbook_name=f"{platform.value} Repository Discovery",
        source_platform=platform
    )

    if isinstance(metadata, TableauRepositoryMetadata):
        # Convert Tableau metadata
        for ds_data in metadata.datasources:
            datasource = BIDatasource(
                datasource_id=str(ds_data.get('datasource_id', '')),
                datasource_name=ds_data.get('datasource_name', 'Unknown'),
                connection_type=ds_data.get('db_class', 'unknown'),
                database_server=ds_data.get('server'),
                database_name=ds_data.get('db_name'),
                source_platform=BIPlatform.TABLEAU
            )

            # Add tables
            if ds_data.get('source_table'):
                datasource.tables.append({
                    'table_name': ds_data.get('source_table'),
                    'schema': ds_data.get('schema_name')
                })

            workbook.datasources.append(datasource)

        # Convert calculated fields
        for cf_data in metadata.calculated_fields:
            calc_type_str = cf_data.get('calculation_type', 'SIMPLE')
            try:
                calc_type = CalculationType(calc_type_str)
            except ValueError:
                calc_type = CalculationType.SIMPLE

            # Extract LOD level
            lod_level = None
            formula = cf_data.get('formula', '')
            if 'FIXED' in calc_type_str:
                lod_level = 'FIXED'
                calc_type = CalculationType.LOD_EXPRESSION
            elif 'INCLUDE' in calc_type_str:
                lod_level = 'INCLUDE'
                calc_type = CalculationType.LOD_EXPRESSION
            elif 'EXCLUDE' in calc_type_str:
                lod_level = 'EXCLUDE'
                calc_type = CalculationType.LOD_EXPRESSION

            calc_field = BICalculatedField(
                field_id=str(cf_data.get('field_id', '')),
                field_name=cf_data.get('field_name', 'Unknown'),
                field_caption=cf_data.get('caption', cf_data.get('field_name', '')),
                calculation_type=calc_type,
                formula=formula,
                data_type=self._map_tableau_datatype(cf_data.get('datatype', '')),
                referenced_fields=self.tableau_field_ref_pattern.findall(formula),
                lod_level=lod_level,
                description=cf_data.get('description'),
                source_platform=BIPlatform.TABLEAU
            )

            # Add to appropriate datasource
            ds_name = cf_data.get('datasource_name')
            for ds in workbook.datasources:
                if ds.datasource_name == ds_name:
                    ds.calculated_fields.append(calc_field)
                    break
            else:
                # Create a placeholder datasource if not found
                if ds_name:
                    new_ds = BIDatasource(
                        datasource_id=f"DS_{ds_name}",
                        datasource_name=ds_name,
                        connection_type='unknown',
                        source_platform=BIPlatform.TABLEAU
                    )
                    new_ds.calculated_fields.append(calc_field)
                    workbook.datasources.append(new_ds)

    elif isinstance(metadata, PowerBIRepositoryMetadata):
        # Convert Power BI metadata
        for ds_data in metadata.datasets:
            datasource = BIDatasource(
                datasource_id=str(ds_data.get('id', '')),
                datasource_name=ds_data.get('name', 'Unknown'),
                connection_type='powerbi_dataset',
                source_platform=BIPlatform.POWER_BI
            )

            # Add tables
            for tbl in metadata.tables:
                if tbl.get('dataset_id') == ds_data.get('id'):
                    datasource.tables.append({
                        'table_name': tbl.get('name'),
                        'table_type': tbl.get('TABLE_TYPE')
                    })

            workbook.datasources.append(datasource)

        # Convert measures to calculated fields
        for m_data in metadata.measures:
            calc_field = BICalculatedField(
                field_id=f"DAX_{m_data.get('MEASURE_NAME', '')}",
                field_name=m_data.get('MEASURE_NAME', 'Unknown'),
                field_caption=m_data.get('MEASURE_CAPTION', m_data.get('MEASURE_NAME', '')),
                calculation_type=CalculationType.DAX_MEASURE,
                formula=m_data.get('EXPRESSION', ''),
                data_type=self._map_powerbi_datatype(m_data.get('DATA_TYPE', '')),
                referenced_fields=self._extract_dax_references(m_data.get('EXPRESSION', '')),
                description=m_data.get('DESCRIPTION'),
                source_platform=BIPlatform.POWER_BI
            )

            # Add to appropriate datasource
            ds_name = m_data.get('dataset_name')
            for ds in workbook.datasources:
                if ds.datasource_name == ds_name:
                    ds.calculated_fields.append(calc_field)
                    break

        # Convert reports to visualizations
        for rpt in metadata.reports:
            viz = BIVisualization(
                viz_id=str(rpt.get('id', '')),
                viz_name=rpt.get('name', 'Unknown'),
                viz_type='report',
                source_platform=BIPlatform.POWER_BI
            )
            workbook.visualizations.append(viz)

    return workbook


def _extract_dax_references(self, formula: str) -> List[str]:
    """Extract field references from DAX formula."""
    if not formula:
        return []
    # Match 'Table'[Column] or [Column] patterns
    pattern = r"'([^']+)'\[([^\]]+)\]|\[([^\]]+)\]"
    matches = re.findall(pattern, formula)
    refs = []
    for match in matches:
        if match[0] and match[1]:
            refs.append(f"{match[0]}[{match[1]}]")
        elif match[2]:
            refs.append(match[2])
    return list(set(refs))


# Monkey-patch the methods onto the class
BIParserUtility._convert_repository_to_workbook = _convert_repository_to_workbook
BIParserUtility._extract_dax_references = _extract_dax_references
