import { ref, computed } from "vue";
import type { Ref } from "vue";
import axios from "../../services/axios.config";
import { FileManagerApi as UploadApi } from "../../api/fileManager.api";

export interface ManagedFile {
  name: string;
  path: string;
  is_directory: boolean;
  size: number;
  file_type: string;
  last_modified: string;
  created_date: string;
  is_hidden: boolean;
  exists?: boolean;
}

// 后端仍提供 GET /file_manager/files 与 DELETE /file_manager/files/{name}，
// 官方前端已不再封装这两个方法，这里就地补上。
const FileManagerApi = {
  listFiles: async (): Promise<ManagedFile[]> =>
    (await axios.get<ManagedFile[]>("/file_manager/files")).data,
  uploadFile: UploadApi.uploadFile.bind(UploadApi),
  deleteFile: async (filename: string): Promise<void> => {
    await axios.delete(`/file_manager/files/${encodeURIComponent(filename)}`);
  },
};

export function useFileManager() {
  const files: Ref<ManagedFile[]> = ref([]);
  const isLoading = ref(true);
  const searchTerm = ref("");

  const filteredFiles = computed(() => {
    const sorted = [...files.value].sort((a, b) => a.name.localeCompare(b.name));
    if (!searchTerm.value) return sorted;
    const term = searchTerm.value.toLowerCase();
    return sorted.filter((f) => f.name.toLowerCase().includes(term));
  });

  const loadFiles = async () => {
    isLoading.value = true;
    try {
      files.value = await FileManagerApi.listFiles();
    } catch (error) {
      console.error("Failed to load files:", error);
      files.value = [];
      throw error;
    } finally {
      isLoading.value = false;
    }
  };

  const uploadFile = async (file: File, onProgress?: (percent: number) => void) => {
    const result = await FileManagerApi.uploadFile(file, onProgress);
    await loadFiles();
    return result;
  };

  const deleteFile = async (filename: string) => {
    await FileManagerApi.deleteFile(filename);
    await loadFiles();
    return filename;
  };

  return {
    files,
    filteredFiles,
    isLoading,
    searchTerm,
    loadFiles,
    uploadFile,
    deleteFile,
  };
}
