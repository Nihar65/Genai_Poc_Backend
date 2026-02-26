import os
import logging
from app.core.config import settings
from app.utils.llm_instance import get_instance_answer
from app.core.agent_pool_config import agent_settings


_logger = logging.getLogger(__name__)


def get_all_file_summary(file_path):
    '''from file path we will remove the file name and return the list of all files in that directory'''
    directory = os.path.dirname(file_path)
    if os.path.exists(directory):
        data_list=[]
        for f in os.listdir(directory):
            if 'summary' in f :
                os.remove(os.path.join(directory, f))
            if os.path.isfile(os.path.join(directory, f)):
                try:
                    with open(os.path.join(directory, f), "r") as f:
                        content = f.read()
                        data_list.append(content)
                        _logger.debug(f"Loaded summary from: {file_path}")
                except Exception as e:
                    _logger.warning(f"Could not read file: {file_path}. Error: {e}", exc_info=True)
                    
        if data_list:
            prompt= {'system_prompt_template': '''
            you are an expert in summarizing documents. Your task is to generate a concise summary from the provided content, focusing on identifying the underlying content such that llm can classify the content.
            The summary should give glimpse of the content such that llm can know that the data is related to documents and pridict the proper intent. so don't miss any important information.
            I am providing you with the list of document summary, please summarize them in a single summary.
            I have already summarized the documents so 
            Length of summary should be max 40 to 50 lines depends on the content.
            - Don't include sentence like "Here is your output" or similar. Directly give the answer only.
            **DOC** {docs}  
            '''}
            answer, cb = get_instance_answer(agent_settings.GET_SUMMARY.get('pool_handler'), prompt, data_list, [],[])
            file_path = os.path.join(directory, f"summary.txt")
            os.makedirs(os.path.dirname(file_path), exist_ok=True)
            with open(file_path, "w") as f:
                f.write(answer)
            return file_path


def get_summary_data(data, module,document_id, company_id,user_ids:list,document_access_type):
    _logger.info(f"Generating summary for company_id={company_id}, document_id={document_id}")

    llm_config = {
        'system_prompt_template': '''
            You are an expert in summarizing documents. Your task is to generate a concise summary from the provided content, focusing on identifying the underlying content such that llm can classify the content.
            The summary should enable accurate classification of the query so that the most relevant document can be provided to the user. Length of summary should be 15 to 20 lines.
            depending on the data of the document, you can incease or decrease as per the content.
            - Don't include sentence like "Here is your output" or similar. Directly give the answer only.
            **DOC** {docs}
        '''
    }

    # answer, cb = get_instance_answer(pool_instance =agent_settings.GET_SUMMARY.get('pool_handler'), llm_config=llm_config, similar_docs=data, history =[],params= [])
    answer = None
    if not answer:
        _logger.error("No summary generated for document.")
        return False
    file_path = ''
    if document_access_type == 2:
        file_path = os.path.join(settings.BASE_DATA_DIR, 'global', f"{document_id}_{module}.txt")
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        with open(file_path, "w") as f:
            f.write(answer)
    elif document_access_type == 1:
        file_path = os.path.join(settings.BASE_DATA_DIR, 'company',str(company_id), f"{document_id}_{module}.txt")
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        with open(file_path, "w") as f:
            f.write(answer)
    elif document_access_type == 0:
        for user_id in user_ids:
            file_path = os.path.join(settings.BASE_DATA_DIR, 'user',  str(company_id),str(user_id), f"{document_id}_{module}.txt")
            os.makedirs(os.path.dirname(file_path), exist_ok=True)
            with open(file_path, "w") as f:
                f.write(answer)
    get_all_file_summary(file_path)
    _logger.info(f"Summary written to file: {file_path}")
    return True


def merge_summary(user_id,company_id):
    _logger.info(f"Merging summaries for company_id={company_id},for user {user_id}")
    company_data_directory = os.path.join(settings.BASE_DATA_DIR, 'company',str(company_id), 'summary.txt')
    user_data_directory = os.path.join(settings.BASE_DATA_DIR, 'user', str(company_id), str(user_id), 'summary.txt')
    global_data_directory = os.path.join(settings.BASE_DATA_DIR, 'global', 'summary.txt')

    data_directories = [company_data_directory, user_data_directory, global_data_directory]
    data_list = []
    
    for directory in data_directories:
        if os.path.exists(directory):
            try:
                with open(directory, "r") as f:
                    content = f.read()
                    data_list.append(content)
                    _logger.info(f"Loaded summary from: {directory}")
            except Exception as e:
                _logger.warning(f"Could not read file: {directory}. Error: {e}")
        else:
            _logger.info(f"No summary file found at: {directory}")
    return data_list

def find_files_with_name(root_dirs:list, target_filename):
    """
    Recursively find files with the same name in subdirectories from the root directory.
    
    Args:
        root_dir (str): The root directory to start the search.
        target_filename (str): The name of the file you're looking for.
    
    Returns:
        List of file paths.
    """
    matching_files = []
    for root_dir in root_dirs:
        for dirpath, dirnames, filenames in os.walk(root_dir):
            if target_filename in filenames:
                full_path = os.path.join(dirpath, target_filename)
                matching_files.append(full_path)
    return matching_files

def delete_summary_file(user_id,module,company_id, document_id,user_type):
    if user_type==3:
        path_to_del= [os.path.join(settings.BASE_DATA_DIR,'user', str(company_id)),str(user_id),f"{document_id}_{module}.txt"]
    elif user_type==2:
        target_filename =  f"{document_id}_{module}.txt"
        root_dirs= [os.path.join(settings.BASE_DATA_DIR,'company', str(company_id)), os.path.join(settings.BASE_DATA_DIR,'user', str(company_id))]
        path_to_del = find_files_with_name(root_dirs, target_filename)
    elif user_type==1:
        target_filename =  f"{document_id}_{module}.txt"
        root_dirs= [os.path.join(settings.BASE_DATA_DIR,'global'),os.path.join(settings.BASE_DATA_DIR,'company'), os.path.join(settings.BASE_DATA_DIR,'user')]
        path_to_del = find_files_with_name(root_dirs, target_filename)
    
    for file_path in path_to_del:
        if os.path.exists(file_path):
            os.remove(file_path)
            os.path.dirname(file_path)
            _logger.info(f"Deleted file: {file_path}")
            file_path=get_all_file_summary(file_path)
            _logger.info(f"Updated summary file: {file_path}")
        else:
            _logger.info(f"File not found for deletion: {file_path}")
    return True

def update_summary_file(new_user_ids,module,company_id, document_id):
    root_dirs = os.path.join(settings.BASE_DATA_DIR, 'user', str(company_id))
    file_name = f"{document_id}_{module}.txt"
    paths_to_del = find_files_with_name([root_dirs], file_name)
    content = None
    if paths_to_del:
        if os.path.isfile(paths_to_del[0]):
            with open(paths_to_del[0], "r") as f:
                content = f.read()
    
    for file_path in paths_to_del:
        if os.path.exists(file_path):
            os.remove(file_path)
            os.path.dirname(file_path)
            _logger.info(f"Deleted file: {file_path}")
            file_path=get_all_file_summary(file_path)
            _logger.info(f"Updated summary file: {file_path}")
        else:
            _logger.info(f"File not found for deletion: {file_path}")

    for new_user_id in new_user_ids:
        user_folder_path = os.path.join(root_dirs, str(new_user_id))
        os.makedirs(user_folder_path, exist_ok=True)
        dest_file_path = os.path.join(user_folder_path, file_name)
        with open(dest_file_path, "w") as f:
            f.write(content)
        get_all_file_summary(dest_file_path)
        _logger.info(f"Copied document {document_id} to new user: {new_user_id}")

    return True





                
                