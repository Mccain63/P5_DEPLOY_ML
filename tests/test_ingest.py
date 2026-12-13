"""Tests pour le module ingest_data.py : pipeline d'ingestion CSV."""
import os
import sys
from unittest.mock import MagicMock, patch, mock_open, call

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from Load_CSV_to_SQL.src.ingest_data import main


class TestIngestMain:
    """Tests pour la fonction main() du pipeline d'ingestion."""

    @patch("Load_CSV_to_SQL.src.ingest_data.run_pipeline")
    @patch("Load_CSV_to_SQL.src.ingest_data.process_csv_with_schema")
    @patch("Load_CSV_to_SQL.src.ingest_data.os.path.exists")
    @patch("Load_CSV_to_SQL.src.ingest_data.os.listdir")
    def test_main_with_valid_csv(
            self,
            mock_listdir,
            mock_exists,
            mock_process_csv,
            mock_run_pipeline,
    ):
        """Un CSV valide doit être traité correctement."""
        # Configurer les mocks
        mock_exists.return_value = True
        mock_listdir.return_value = ["data.csv", "other.txt"]
        mock_process_csv.return_value = True  # Simuler un succès

        # Exécuter
        main()

        # Should have called process_csv_with_schema
        assert mock_process_csv.called

        # Should have called run_pipeline
        assert mock_run_pipeline.called
        mock_run_pipeline.assert_called_once_with("donnees_batiment", "consobat_cleaned")

    @patch("Load_CSV_to_SQL.src.ingest_data.run_pipeline")
    @patch("Load_CSV_to_SQL.src.ingest_data.process_csv_with_schema")
    @patch("Load_CSV_to_SQL.src.ingest_data.os.path.exists")
    @patch("Load_CSV_to_SQL.src.ingest_data.os.listdir")
    def test_main_with_empty_csv_file(
            self,
            mock_listdir,
            mock_exists,
            mock_process_csv,
            mock_run_pipeline,
    ):
        """Un CSV vide doit être géré correctement."""
        mock_exists.return_value = True
        mock_listdir.return_value = ["empty.csv"]
        mock_process_csv.return_value = True  # Simuler un succès (CSV vide mais valide)

        # Should not raise
        main()

        # pipeline should still run
        assert mock_run_pipeline.called

    @patch("Load_CSV_to_SQL.src.ingest_data.run_pipeline")
    @patch("Load_CSV_to_SQL.src.ingest_data.process_csv_with_schema")
    @patch("Load_CSV_to_SQL.src.ingest_data.os.path.exists")
    @patch("Load_CSV_to_SQL.src.ingest_data.os.listdir")
    def test_main_with_invalid_csv(
            self,
            mock_listdir,
            mock_exists,
            mock_process_csv,
            mock_run_pipeline,
    ):
        """Un CSV invalide doit lever une exception."""
        mock_exists.return_value = True
        mock_listdir.return_value = ["invalid.csv"]
        mock_process_csv.side_effect = Exception("Invalid CSV format")

        # Should exit with error code
        with pytest.raises(SystemExit):
            main()

    @patch("Load_CSV_to_SQL.src.ingest_data.os.path.exists")
    def test_main_no_data_file(self, mock_exists):
        """Si le fichier de données n'existe pas, doit quitter avec code 1."""
        mock_exists.return_value = False

        with pytest.raises(SystemExit) as exc_info:
            main()

        assert exc_info.value.code == 1

    @patch("Load_CSV_to_SQL.src.ingest_data.run_pipeline")
    @patch("Load_CSV_to_SQL.src.ingest_data.process_csv_with_schema")
    @patch("Load_CSV_to_SQL.src.ingest_data.os.path.exists")
    @patch("Load_CSV_to_SQL.src.ingest_data.os.listdir")
    def test_main_multiple_files(
            self,
            mock_listdir,
            mock_exists,
            mock_process_csv,
            mock_run_pipeline,
    ):
        """Plusieurs CSV doivent être traités en boucle."""
        mock_exists.return_value = True
        mock_listdir.return_value = ["file1.csv", "file2.csv", "file3.csv"]
        mock_process_csv.return_value = True

        main()

        # Should have called process_csv_with_schema for each file
        # Note: on compte les appels, pas les fichiers (car on filtre .csv)
        assert mock_process_csv.call_count == 3

    @patch("Load_CSV_to_SQL.src.ingest_data.run_pipeline")
    @patch("Load_CSV_to_SQL.src.ingest_data.process_csv_with_schema")
    @patch("Load_CSV_to_SQL.src.ingest_data.os.path.exists")
    @patch("Load_CSV_to_SQL.src.ingest_data.os.listdir")
    def test_main_single_file(
            self,
            mock_listdir,
            mock_exists,
            mock_process_csv,
            mock_run_pipeline,
    ):
        """Un seul CSV doit être traité correctement."""
        mock_exists.return_value = True
        mock_listdir.return_value = ["data.csv"]
        mock_process_csv.return_value = True

        main()

        # Should have called process_csv_with_schema
        assert mock_process_csv.called
        mock_process_csv.assert_called_once()

        # Should have called run_pipeline
        assert mock_run_pipeline.called


class TestIngestModule:
    """Tests pour le module ingest_data dans son ensemble."""

    def test_module_import(self):
        """Le module doit être importable."""
        import Load_CSV_to_SQL.src.ingest_data

        assert hasattr(Load_CSV_to_SQL.src.ingest_data, "main")

    def test_main_function_exists(self):
        """La fonction main doit exister."""
        from Load_CSV_to_SQL.src.ingest_data import main

        assert callable(main)
